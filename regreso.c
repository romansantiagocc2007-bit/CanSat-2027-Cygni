/* Regreso autonomo a la estacion (BMI088 y BME680 deben leerse a 10 Hz o mas).
 * SUPUESTOS: motores 1 y 2 a la izquierda, 3 y 4 a la derecha; con DIR=0 avanzan.
 * CubeMX: etiquetar pines como en el pinout; TIM3 CH1-CH4 en PWM. */
#include "telemetria.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

extern TIM_HandleTypeDef htim3;
extern UART_HandleTypeDef huart1;

enum { SIN_HOME, LISTO, EN_VUELO, REGRESANDO, DETENIDO, LLEGO };
static int state = SIN_HOME;
static double home_lat, home_lon;
static float ground_pres, ref_h;
static uint32_t still_ms;

/* 1 = permite STOP y reenvios (SOLO pruebas). En competencia: 0 (RS-08). */
#define MODO_PRUEBA     0

#define RAD             0.017453292519943
#define AIRBORNE_M      15.0f   /* sobre el suelo = esta volando */
#define GROUND_M        6.0f    /* aterrizo: cerca de la altura inicial */
#define LANDED_BAND_M   1.5f    /* variacion maxima en reposo */
#define LANDED_MS       3000u
#define ARRIVE_M        2.5

static float height(float pres)   /* m sobre el punto de armado (barometro) */
{
    return 44330.0f * (1.0f - powf(pres / ground_pres, 0.1903f));
}

/* left y right: 0.0 a 1.0 */
static void motors(float left, float right)
{
    uint32_t top = __HAL_TIM_GET_AUTORELOAD(&htim3);
    HAL_GPIO_WritePin(MOTOR1_DIR_GPIO_Port, MOTOR1_DIR_Pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(MOTOR2_DIR_GPIO_Port, MOTOR2_DIR_Pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(MOTOR3_DIR_GPIO_Port, MOTOR3_DIR_Pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(MOTOR4_DIR_GPIO_Port, MOTOR4_DIR_Pin, GPIO_PIN_RESET);
    __HAL_TIM_SET_COMPARE(&htim3, TIM_CHANNEL_1, (uint32_t)(left * top));
    __HAL_TIM_SET_COMPARE(&htim3, TIM_CHANNEL_2, (uint32_t)(left * top));
    __HAL_TIM_SET_COMPARE(&htim3, TIM_CHANNEL_3, (uint32_t)(right * top));
    __HAL_TIM_SET_COMPARE(&htim3, TIM_CHANNEL_4, (uint32_t)(right * top));
    HAL_GPIO_WritePin(MOTOREN_GPIO_Port, MOTOREN_Pin,
                      (left > 0 || right > 0) ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

static void reply(const char *data)
{
    char cmd[120];
    int m = snprintf(cmd, sizeof cmd, "AT+SEND=2,%u,%s\r\n", (unsigned)strlen(data), data);
    HAL_UART_Transmit(&huart1, (uint8_t *)cmd, (uint16_t)m, 200);
}

/* line: "+RCV=2,<len>,<datos>,<rssi>,<snr>" */
void Rover_OnLoRaLine(const char *line, const Telemetry *t)
{
    int addr, len, off = 0;
    char data[64], msg[80];
    double lat, lon;
    if (sscanf(line, "+RCV=%d,%d,%n", &addr, &len, &off) < 2 || !off) return;
    if (addr != 2 || len <= 0 || len >= (int)sizeof data || (int)strlen(line + off) < len) return;
    memcpy(data, line + off, len);
    data[len] = '\0';
    if (!MODO_PRUEBA && state != SIN_HOME) {   /* enlace de subida bloqueado */
        /* solo repite la confirmacion si se perdio, sin cambiar nada */
        if (state == LISTO && sscanf(data, "HOME:%lf:%lf", &lat, &lon) == 2 &&
            fabs(lat - home_lat) < 1e-6 && fabs(lon - home_lon) < 1e-6) {
            snprintf(msg, sizeof msg, "homelat:%.6f,homelon:%.6f,state:1", lat, lon);
            reply(msg);
        }
        return;
    }

    if (strcmp(data, "STOP") == 0) {
        motors(0, 0);
        state = DETENIDO;
        snprintf(msg, sizeof msg, "state:%d", state);
        reply(msg);
    } else if (sscanf(data, "HOME:%lf:%lf", &lat, &lon) == 2 &&
               fabs(lat) <= 90 && fabs(lon) <= 180) {
        if (!t->fix_ms || t->pres <= 0) return;  /* sin GPS o barometro no se arma */
        home_lat = lat;
        home_lon = lon;
        if (state == SIN_HOME || state == DETENIDO || state == LLEGO) {
            ground_pres = t->pres;       /* enviar ANTES de colocar en el dron */
            state = LISTO;
        }
        snprintf(msg, sizeof msg, "homelat:%.6f,homelon:%.6f,state:%d", lat, lon, state);
        reply(msg);
    }
}

void Rover_Update(const Telemetry *t)
{
    uint32_t now = HAL_GetTick();

    if (state == LISTO && height(t->pres) > AIRBORNE_M) {
        state = EN_VUELO;
        ref_h = height(t->pres);
        still_ms = now;
    } else if (state == EN_VUELO) {
        float h = height(t->pres);
        float g = sqrtf(t->ax * t->ax + t->ay * t->ay + t->az * t->az);
        if (h > GROUND_M || fabsf(h - ref_h) > LANDED_BAND_M || fabsf(g - 1.0f) > 0.3f) {
            ref_h = h;
            still_ms = now;
        } else if (now - still_ms >= LANDED_MS) {
            state = REGRESANDO;
        }
    }

    if (state != REGRESANDO) { motors(0, 0); return; }

    /* Sin GPS o con falla: pausa y reintenta, no hay quien intervenga */
    if (!t->fix_ms || now - t->fix_ms > 2000u ||
        HAL_GPIO_ReadPin(MOTOR_FAULT_L_GPIO_Port, MOTOR_FAULT_L_Pin) == GPIO_PIN_RESET) {
        motors(0, 0);
        return;
    }
    double dy = (home_lat - t->lat) * 111320.0;
    double dx = (home_lon - t->lon) * 111320.0 * cos(t->lat * RAD);
    if (sqrt(dx * dx + dy * dy) <= ARRIVE_M) { motors(0, 0); state = LLEGO; return; }
    if (t->speed <= 0.5f) { motors(0.8f, 0.8f); return; }  /* avanzar para obtener rumbo */

    float err = (float)(atan2(dx, dy) / RAD) - t->course;
    while (err > 180) err -= 360;
    while (err < -180) err += 360;
    float turn = fmaxf(-0.3f, fminf(0.3f, err / 150.0f));
    motors(0.7f + turn, 0.7f - turn);
}
