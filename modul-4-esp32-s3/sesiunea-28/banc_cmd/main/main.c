#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_system.h"

#define VERSIUNE   "banc-1.0"
#define LED_GPIO   GPIO_NUM_5
#define BTN_GPIO   GPIO_NUM_6
#define ADC_GPIO   4
#define UART_PORT  UART_NUM_0       // consola: portul "COM" (4.1)
#define LINIE_MAX  64
#define PRAG       3                // debouncing, ca in 4.3
#define N_CITIRI   64               // mediere, ca in 4.4
#define R1_OHM     56000.0f         // valorile MASURATE (3.2)
#define R2_OHM     47000.0f

static adc_oneshot_unit_handle_t s_adc;
static adc_channel_t s_canal;
static adc_cali_handle_t s_cali;
static int s_are_cali, s_led, s_btn_stabil = 1, s_btn_contor;
static uint32_t s_apasari;

static void raspunde(const char *text)            // fiecare raspuns = o linie
{
    uart_write_bytes(UART_PORT, text, strlen(text));
    uart_write_bytes(UART_PORT, "\n", 1);
}

static void cmd_adc(void)
{
    int64_t s = 0, sp = 0;
    for (int i = 0; i < N_CITIRI; i++) {
        int b;
        if (adc_oneshot_read(s_adc, s_canal, &b) != ESP_OK) { raspunde("ERR,adc"); return; }
        s += b; sp += (int64_t)b * b;
    }
    float m = (float)s / N_CITIRI, sg = sqrtf((float)sp / N_CITIRI - m * m);
    int mv = -1;
    if (s_are_cali) adc_cali_raw_to_voltage(s_cali, (int)lroundf(m), &mv);
    float k = R2_OHM / (R1_OHM + R2_OHM);
    char r[80];
    snprintf(r, sizeof r, "ADC,%.1f,%.1f,%d,%.0f", m, sg, mv, mv >= 0 ? mv / k : -1.0f);
    raspunde(r);
}

static void executa(char *linie)
{
    char r[64];
    if (strcmp(linie, "PING") == 0)       raspunde("PONG");
    else if (strcmp(linie, "VER?") == 0) { snprintf(r, sizeof r, "VER,%s", VERSIUNE); raspunde(r); }
    else if (strcmp(linie, "LED?") == 0) { snprintf(r, sizeof r, "LED,%d", s_led); raspunde(r); }
    else if (strncmp(linie, "LED ", 4) == 0) {
        const char *a = linie + 4;
        if ((a[0] == '0' || a[0] == '1') && a[1] == '\0') {
            s_led = a[0] - '0';
            gpio_set_level(LED_GPIO, s_led);
            snprintf(r, sizeof r, "OK,LED,%d", s_led); raspunde(r);
        } else raspunde("ERR,arg");
    }
    else if (strcmp(linie, "BTN?") == 0) { snprintf(r, sizeof r, "BTN,%d,%lu", s_btn_stabil, (unsigned long)s_apasari); raspunde(r); }
    else if (strcmp(linie, "ADC?") == 0)  cmd_adc();
    else if (strcmp(linie, "RESET") == 0) { raspunde("OK,RESET"); uart_wait_tx_done(UART_PORT, pdMS_TO_TICKS(100)); esp_restart(); }
    else raspunde("ERR,cmd");
}

static void initializeaza(void)
{
    gpio_config_t led = { .pin_bit_mask = 1ULL << LED_GPIO, .mode = GPIO_MODE_OUTPUT };
    ESP_ERROR_CHECK(gpio_config(&led));
    gpio_config_t btn = { .pin_bit_mask = 1ULL << BTN_GPIO, .mode = GPIO_MODE_INPUT,
                          .pull_up_en = GPIO_PULLUP_DISABLE, .pull_down_en = GPIO_PULLDOWN_DISABLE };
    ESP_ERROR_CHECK(gpio_config(&btn));

    adc_unit_t unit;
    ESP_ERROR_CHECK(adc_oneshot_io_to_channel(ADC_GPIO, &unit, &s_canal));
    adc_oneshot_unit_init_cfg_t u = { .unit_id = unit };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&u, &s_adc));
    adc_oneshot_chan_cfg_t c = { .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, s_canal, &c));
    adc_cali_curve_fitting_config_t k = { .unit_id = unit, .chan = s_canal,
                                          .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT };
    s_are_cali = (adc_cali_create_scheme_curve_fitting(&k, &s_cali) == ESP_OK);

    ESP_ERROR_CHECK(uart_driver_install(UART_PORT, 1024, 0, 0, NULL, 0));
}

void app_main(void)
{
    initializeaza();
    char r[48];
    snprintf(r, sizeof r, "READY,%s,%d,%d", VERSIUNE, (int)esp_reset_reason(), s_are_cali);
    raspunde(r);                                        // primul semn de viata, cu motivul resetului

    char linie[LINIE_MAX];
    int n = 0, prea_lunga = 0;
    uint8_t c;
    while (1) {
        // asteapta un octet cel mult 10 ms; timpul acesta e si "tick-ul" pentru buton
        while (uart_read_bytes(UART_PORT, &c, 1, pdMS_TO_TICKS(10)) == 1) {
            if (c == '\r') continue;
            if (c == '\n') {                            // sfarsitul liniei: exact UN raspuns
                linie[n] = '\0';
                if (prea_lunga) raspunde("ERR,linie_lunga");
                else if (n > 0) executa(linie);
                n = 0; prea_lunga = 0;
                continue;
            }
            if (n < LINIE_MAX - 1) linie[n++] = (char)c;
            else prea_lunga = 1;                         // aruncam restul pana la '\n'
        }
        int brut = gpio_get_level(BTN_GPIO);             // debouncing (4.3)
        if (brut != s_btn_stabil) {
            if (++s_btn_contor >= PRAG) { s_btn_stabil = brut; s_btn_contor = 0; if (!brut) s_apasari++; }
        } else s_btn_contor = 0;
    }
}
