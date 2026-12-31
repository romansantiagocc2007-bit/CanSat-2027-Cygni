/* Diagnostico general de la PCB DeTerrA (STM32H562RGT6, HAL).
 * Llamar Debug_PCB() despues de las inicializaciones MX_..., en lugar de la mision.
 * CubeMX: etiquetas como en el pinout; I2C1, I2C2, SPI1 (8 bits, modo 0, <=10 MHz),
 * USART1 115200, USART2 9600, TIM3 CH1-CH4 PWM.
 * Resultados: ver "dbg" en Live Expressions (ST-Link) y en la consola de la estacion.
 * BURN_WIRE_EN no se toca. */
#include "main.h"
#include <stdio.h>
#include <string.h>

extern I2C_HandleTypeDef hi2c1, hi2c2;
extern SPI_HandleTypeDef hspi1;
extern UART_HandleTypeDef huart1, huart2;
extern TIM_HandleTypeDef htim3;

#define PROBAR_MOTORES 0   /* 1 solo con las ruedas LEVANTADAS */

typedef struct {
    int bmm350, bme680, ina228, bmi_acc, bmi_gyr, gps, lora;   /* 1 = OK */
    int sd_pin, motor_fault;
    float vbus;
    uint8_t i2c1[8], i2c2[8];   /* direcciones encontradas */
} Debug;
volatile Debug dbg;

#define PIN(name, v) HAL_GPIO_WritePin(name##_GPIO_Port, name##_Pin, (v) ? GPIO_PIN_SET : GPIO_PIN_RESET)
#define READ(name)   HAL_GPIO_ReadPin(name##_GPIO_Port, name##_Pin)

static void report(const char *txt)
{
    char cmd[120];
    int m = snprintf(cmd, sizeof cmd, "AT+SEND=2,%u,%s\r\n", (unsigned)strlen(txt), txt);
    HAL_UART_Transmit(&huart1, (uint8_t *)cmd, (uint16_t)m, 200);
    HAL_Delay(1500);
}

static void scan(I2C_HandleTypeDef *h, volatile uint8_t *found)
{
    int n = 0;
    for (uint8_t a = 0x08; a < 0x78 && n < 8; a++)
        if (HAL_I2C_IsDeviceReady(h, a << 1, 2, 5) == HAL_OK) found[n++] = a;
}

static int i2c_read(I2C_HandleTypeDef *h, uint8_t addr, uint8_t reg, uint8_t *b, int n)
{
    return HAL_I2C_Mem_Read(h, addr << 1, reg, I2C_MEMADD_SIZE_8BIT, b, n, 50) == HAL_OK;
}

/* acc requiere un byte "dummy" antes del dato; el giroscopio no */
static uint8_t bmi_id(int acc)
{
    uint8_t tx[3] = {0x80, 0, 0}, rx[3] = {0};
    if (acc) PIN(IMU3_NCS_ACC, 0); else PIN(IMU3_NCS_GYR, 0);
    HAL_SPI_TransmitReceive(&hspi1, tx, rx, acc ? 3 : 2, 50);
    PIN(IMU3_NCS_ACC, 1);
    PIN(IMU3_NCS_GYR, 1);
    return acc ? rx[2] : rx[1];
}

static int uart_wait(UART_HandleTypeDef *h, const char *want, uint32_t ms)
{
    char buf[128] = {0};
    int n = 0;
    uint32_t start = HAL_GetTick();
    while (HAL_GetTick() - start < ms) {
        uint8_t c;
        __HAL_UART_CLEAR_OREFLAG(h);
        if (HAL_UART_Receive(h, &c, 1, 20) != HAL_OK) continue;
        if (n >= (int)sizeof buf - 1) n = 0;
        buf[n++] = (char)c;
        buf[n] = '\0';
        if (strstr(buf, want)) return 1;
    }
    return 0;
}

void Debug_PCB(void)
{
    uint8_t b[4];
    char msg[100];

    PIN(MOTOREN, 0);
    PIN(IMU3_NCS_ACC, 1);
    PIN(IMU3_NCS_GYR, 1);
    PIN(LORA_RST, 0); HAL_Delay(200); PIN(LORA_RST, 1); HAL_Delay(1000);

    /* 1. indicadores: observar y escuchar en este orden */
    PIN(LED_STATUS, 1); HAL_Delay(700); PIN(LED_STATUS, 0);
    PIN(LED_ERROR, 1);  HAL_Delay(700); PIN(LED_ERROR, 0);
    PIN(LED_COMM, 1);   HAL_Delay(700); PIN(LED_COMM, 0);
    PIN(BUZZER_EN, 1);  HAL_Delay(200); PIN(BUZZER_EN, 0);

    /* 2. sensores */
    scan(&hi2c1, dbg.i2c1);
    scan(&hi2c2, dbg.i2c2);
    dbg.bmm350 = i2c_read(&hi2c1, 0x14, 0x00, b, 3) && b[2] == 0x33;  /* 2 dummy */
    dbg.bme680 = i2c_read(&hi2c2, 0x76, 0xD0, b, 1) && b[0] == 0x61;
    dbg.ina228 = i2c_read(&hi2c2, 0x40, 0x3E, b, 2) && b[0] == 0x54 && b[1] == 0x49;
    if (i2c_read(&hi2c2, 0x40, 0x05, b, 3))
        dbg.vbus = (((uint32_t)b[0] << 16 | b[1] << 8 | b[2]) >> 4) * 195.3125e-6f;
    bmi_id(1);                       /* primera lectura: activa SPI en el acc */
    HAL_Delay(5);
    dbg.bmi_acc = bmi_id(1) == 0x1E;
    dbg.bmi_gyr = bmi_id(0) == 0x0F;

    /* 3. comunicaciones */
    HAL_UART_Transmit(&huart1, (uint8_t *)"AT\r\n", 4, 100);
    dbg.lora = uart_wait(&huart1, "+OK", 1000);
    dbg.gps = uart_wait(&huart2, "$G", 3000);   /* solo enlace, no senal */

    dbg.sd_pin = READ(SD_DETECT);
    dbg.motor_fault = READ(MOTOR_FAULT_L) == GPIO_PIN_RESET;

#if PROBAR_MOTORES
    const uint32_t ch[4] = {TIM_CHANNEL_1, TIM_CHANNEL_2, TIM_CHANNEL_3, TIM_CHANNEL_4};
    PIN(MOTOR1_DIR, 0); PIN(MOTOR2_DIR, 0); PIN(MOTOR3_DIR, 0); PIN(MOTOR4_DIR, 0);
    for (int i = 0; i < 4; i++) { __HAL_TIM_SET_COMPARE(&htim3, ch[i], 0); HAL_TIM_PWM_Start(&htim3, ch[i]); }
    PIN(MOTOREN, 1);
    for (int i = 0; i < 4; i++) {    /* motor 1, 2, 3, 4: uno a la vez */
        __HAL_TIM_SET_COMPARE(&htim3, ch[i], (__HAL_TIM_GET_AUTORELOAD(&htim3) * 4) / 10);
        HAL_Delay(1000);
        if (READ(MOTOR_FAULT_L) == GPIO_PIN_RESET) dbg.motor_fault = i + 1;
        __HAL_TIM_SET_COMPARE(&htim3, ch[i], 0);
        HAL_Delay(1000);
    }
    PIN(MOTOREN, 0);
#endif

    PIN(LED_ERROR, !(dbg.bmm350 && dbg.bme680 && dbg.ina228 && dbg.bmi_acc &&
                     dbg.bmi_gyr && dbg.gps && dbg.lora));
    PIN(LED_STATUS, 1);              /* prueba terminada */

    for (;;) {                       /* repite el resumen */
        snprintf(msg, sizeof msg, "BMM=%d BME=%d INA=%d ACC=%d GYR=%d GPS=%d LORA=%d",
                 dbg.bmm350, dbg.bme680, dbg.ina228, dbg.bmi_acc, dbg.bmi_gyr, dbg.gps, dbg.lora);
        report(msg);
        snprintf(msg, sizeof msg, "SDpin=%d FAULT=%d VBUS=%.2fV", dbg.sd_pin, dbg.motor_fault, dbg.vbus);
        report(msg);
        HAL_Delay(5000);
    }
}
