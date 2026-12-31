/* DeTerrA - STM32H562RGT6. Agregar al proyecto generado con CubeMX (HAL).
 * USART1 (PB14/PB15, 115200) = RYLR998 | USART2 (PA2/PA3, 9600) = MAX-M10M
 * Activar en el enlazador: -u _printf_float
 * NO incluye los controladores de BMI088, BME680 ni INA228. */
#include "telemetria.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern UART_HandleTypeDef huart1;


static double nmea_deg(const char *v, char hemi)   /* ddmm.mmmm -> grados */
{
    double raw = atof(v);
    int deg = (int)(raw / 100);
    double out = deg + (raw - deg * 100) / 60.0;
    return (hemi == 'S' || hemi == 'W') ? -out : out;
}

/* Llamar con cada línea NMEA completa; la línea se modifica. */
void GNSS_Parse(char *line, Telemetry *t)
{
    char *f[20], *p = line, sum = 0;
    int n = 0;
    char *star = strchr(line, '*');
    if (line[0] != '$' || !star) return;
    for (char *c = line + 1; c < star; c++) sum ^= *c;
    if (sum != (char)strtol(star + 1, NULL, 16)) return;
    *star = '\0';
    f[n++] = p;
    while (n < 20 && (p = strchr(p, ',')) != NULL) { *p++ = '\0'; f[n++] = p; }

    if (strstr(f[0], "GGA") && n > 9 && atoi(f[6]) > 0) {
        t->lat = nmea_deg(f[2], f[3][0]);
        t->lon = nmea_deg(f[4], f[5][0]);
        t->alt = (float)atof(f[9]);
        t->fix_ms = HAL_GetTick();
    } else if (strstr(f[0], "RMC") && n > 7 && f[2][0] == 'A') {
        t->speed = (float)atof(f[7]) * 0.514444f;   /* nudos -> m/s */
        t->course = (float)atof(f[8]);
    }
}

/* Enviar cada 2 s a la estación terrena (dirección 2). */
void Telemetry_Send(const Telemetry *t)
{
    char data[241], cmd[270];
    int n = snprintf(data, sizeof data,
        "lat:%.6f,lon:%.6f,alt:%.1f,speed:%.2f,pres:%.2f,temp:%.2f,"
        "ax:%.3f,ay:%.3f,az:%.3f,gx:%.1f,gy:%.1f,gz:%.1f",
        t->lat, t->lon, t->alt, t->speed, t->pres, t->temp,
        t->ax, t->ay, t->az, t->gx, t->gy, t->gz);
    if (n <= 0 || n > 240) return;                  /* límite del RYLR998 */
    int m = snprintf(cmd, sizeof cmd, "AT+SEND=2,%d,%s\r\n", n, data);
    HAL_UART_Transmit(&huart1, (uint8_t *)cmd, (uint16_t)m, 200);
}
