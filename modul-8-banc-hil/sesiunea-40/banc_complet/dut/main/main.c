#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/ledc.h"
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_random.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "esp_mac.h"

#define VERSIUNE    "dut-1.1"
#define SIG_GPIO    18          // spre SIG al modulului MOSFET (6.2)
#define LED_GPIO    5           // LED-ul din ramura A (3.5), cu 270 Ohm
#define BTN_GPIO    6           // butonul din ramura B (3.5): pull-up extern 10 kOhm, buton la GND
#define PRAG        3           // debouncing: 3 citiri identice la 10 ms (4.3)
#define SHUNT_GPIO  1           // ADC1_CH0: tensiunea pe shunt, prin 10 kOhm (0 dB: 0 ... ~950 mV)
#define DRENA_GPIO  4           // ADC1_CH3: drena prin divizorul 56k/47k (12 dB)
#define BITI        10          // rezolutia PWM: 1024 de trepte
#define N_ESANT     1000        // esantioane pe fiecare canal, la fiecare MEAS?
#define UART_PORT   UART_NUM_0
#define LINIE_MAX   64

typedef struct { adc_channel_t canal; adc_cali_handle_t cali; } intrare_t;

static adc_oneshot_unit_handle_t s_adc;
static intrare_t s_shunt, s_drena;
static uint32_t s_f = 1000, s_d = 0;
static int s_are_cali, s_led;
static volatile int s_btn_stabil = 1;          // 1 = eliberat (pull-up), 0 = apasat
static volatile uint32_t s_apasari;

static void task_buton(void *arg)              // debouncing din 4.3, intr-un task separat
{
    TickType_t ultim = xTaskGetTickCount();
    int contor = 0;
    while (1) {
        int brut = gpio_get_level(BTN_GPIO);
        if (brut != s_btn_stabil) {
            if (++contor >= PRAG) {
                s_btn_stabil = brut;
                contor = 0;
                if (!brut) s_apasari++;        // numaram la APASARE, nu la eliberare
            }
        } else contor = 0;
        vTaskDelayUntil(&ultim, pdMS_TO_TICKS(10));   // perioada fixa: 10 ms (un tick, 4.2)
    }
}

static void raspunde(const char *text)               // fiecare raspuns = o linie (4.5)
{
    uart_write_bytes(UART_PORT, text, strlen(text));
    uart_write_bytes(UART_PORT, "\n", 1);
}

static int pregateste(int gpio, adc_atten_t atten, intrare_t *in)
{
    adc_unit_t unit;
    ESP_ERROR_CHECK(adc_oneshot_io_to_channel(gpio, &unit, &in->canal));
    adc_oneshot_chan_cfg_t c = { .atten = atten, .bitwidth = ADC_BITWIDTH_DEFAULT };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, in->canal, &c));
    adc_cali_curve_fitting_config_t k = { .unit_id = unit, .chan = in->canal,
                                          .atten = atten, .bitwidth = ADC_BITWIDTH_DEFAULT };
    return adc_cali_create_scheme_curve_fitting(&k, &in->cali) == ESP_OK;
}

static int citeste_mv(intrare_t *in)
{
    int brut, mv;
    ESP_ERROR_CHECK(adc_oneshot_read(s_adc, in->canal, &brut));
    ESP_ERROR_CHECK(adc_cali_raw_to_voltage(in->cali, brut, &mv));   // calibram fiecare esantion
    return mv;
}

static void cmd_meas(void)
{
    int64_t s1 = 0, s1p = 0, s2 = 0;
    for (int i = 0; i < N_ESANT; i++) {
        int a = citeste_mv(&s_shunt), b = citeste_mv(&s_drena);
        s1 += a; s1p += (int64_t)a * a; s2 += b;
        esp_rom_delay_us(20 + esp_random() % 40);   // pas aleator: esantioanele nu se aliniaza cu PWM-ul
    }
    float m1 = (float)s1 / N_ESANT, m2 = (float)s2 / N_ESANT;
    float sg = sqrtf(fmaxf((float)s1p / N_ESANT - m1 * m1, 0.0f));
    char r[80];
    snprintf(r, sizeof r, "MEAS,%.1f,%.1f,%.1f,%d", m1, m2, sg, N_ESANT);
    raspunde(r);                                     // doar ce s-a MASURAT; diagnosticul il face PC-ul
}

static int aplica_pwm(uint32_t f, uint32_t d)
{
    if (ledc_set_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0, f) != ESP_OK) return 0;
    uint32_t cnt = (d * (1u << BITI)) / 100;        // 100 % = 1024 (de verificat, 6.2)
    ESP_ERROR_CHECK(ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, cnt));
    ESP_ERROR_CHECK(ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0));
    s_f = f; s_d = d;
    return 1;
}

static int citeste_pwm(const char *a, long *f, long *d)   // "1000 50" -> f, d
{
    char *e;
    *f = strtol(a, &e, 10);
    if (e == a || *e != ' ') return 0;
    a = e + 1;
    *d = strtol(a, &e, 10);
    if (e == a || *e != '\0') return 0;
    return *f >= 100 && *f <= 40000 && *d >= 0 && *d <= 100;
}

static void executa(char *linie)
{
    char r[64];
    long f, d;
    if (strcmp(linie, "PING") == 0)       raspunde("PONG");
    else if (strcmp(linie, "VER?") == 0) { snprintf(r, sizeof r, "VER,%s", VERSIUNE); raspunde(r); }
    else if (strcmp(linie, "ID?") == 0) {             // identitatea placii: adresa MAC din eFuse (8.2)
        uint8_t mac[6];
        esp_read_mac(mac, ESP_MAC_WIFI_STA);
        snprintf(r, sizeof r, "ID,%02x:%02x:%02x:%02x:%02x:%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
        raspunde(r);
    }
    else if (strcmp(linie, "BTN?") == 0) {
        snprintf(r, sizeof r, "BTN,%d,%lu", s_btn_stabil, (unsigned long)s_apasari); raspunde(r);
    }
    else if (strcmp(linie, "BTN 0") == 0) { s_apasari = 0; raspunde("OK,BTN,0"); }
    else if (strcmp(linie, "LED?") == 0) { snprintf(r, sizeof r, "LED,%d", s_led); raspunde(r); }
    else if (strcmp(linie, "LED 0") == 0 || strcmp(linie, "LED 1") == 0) {
        s_led = linie[4] - '0';
        gpio_set_level(LED_GPIO, s_led);              // linia pe care o verifica analizorul (7.3)
        snprintf(r, sizeof r, "OK,LED,%d", s_led); raspunde(r);
    }
    else if (strcmp(linie, "PWM?") == 0) { snprintf(r, sizeof r, "PWM,%lu,%lu", (unsigned long)s_f, (unsigned long)s_d); raspunde(r); }
    else if (strncmp(linie, "PWM ", 4) == 0) {
        if (citeste_pwm(linie + 4, &f, &d) && aplica_pwm((uint32_t)f, (uint32_t)d)) {
            snprintf(r, sizeof r, "OK,PWM,%lu,%ld",
                     (unsigned long)ledc_get_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0), d);
            raspunde(r);
        } else raspunde("ERR,arg");
    }
    else if (strcmp(linie, "MEAS?") == 0) cmd_meas();
    else if (strcmp(linie, "RESET") == 0) { raspunde("OK,RESET"); uart_wait_tx_done(UART_PORT, pdMS_TO_TICKS(100)); esp_restart(); }
    else raspunde("ERR,cmd");
}

static void initializeaza(void)
{
    ledc_timer_config_t timer = {
        .speed_mode = LEDC_LOW_SPEED_MODE, .timer_num = LEDC_TIMER_0,
        .duty_resolution = BITI, .freq_hz = 1000, .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_ERROR_CHECK(ledc_timer_config(&timer));
    ledc_channel_config_t canal = {
        .gpio_num = SIG_GPIO, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = LEDC_CHANNEL_0,
        .timer_sel = LEDC_TIMER_0, .duty = 0, .hpoint = 0,      // pornim cu sarcina OPRITA
    };
    ESP_ERROR_CHECK(ledc_channel_config(&canal));

    gpio_config_t led = { .pin_bit_mask = 1ULL << LED_GPIO, .mode = GPIO_MODE_OUTPUT };
    ESP_ERROR_CHECK(gpio_config(&led));
    gpio_set_level(LED_GPIO, 0);

    gpio_config_t btn = { .pin_bit_mask = 1ULL << BTN_GPIO, .mode = GPIO_MODE_INPUT,
                          .pull_up_en = GPIO_PULLUP_DISABLE, .pull_down_en = GPIO_PULLDOWN_DISABLE };
    ESP_ERROR_CHECK(gpio_config(&btn));        // pull-up-ul e extern (10 kOhm, 3.5)
    xTaskCreate(task_buton, "buton", 2048, NULL, 5, NULL);

    adc_oneshot_unit_init_cfg_t u = { .unit_id = ADC_UNIT_1 };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&u, &s_adc));
    s_are_cali = pregateste(SHUNT_GPIO, ADC_ATTEN_DB_0, &s_shunt)
               & pregateste(DRENA_GPIO, ADC_ATTEN_DB_12, &s_drena);
    if (!s_are_cali) { printf("ERR,cali\n"); while (1) vTaskDelay(pdMS_TO_TICKS(1000)); }

    ESP_ERROR_CHECK(uart_driver_install(UART_PORT, 1024, 0, 0, NULL, 0));
}

void app_main(void)
{
    initializeaza();
    char r[48];
    snprintf(r, sizeof r, "READY,%s,%d,%d", VERSIUNE, (int)esp_reset_reason(), s_are_cali);
    raspunde(r);

    char linie[LINIE_MAX];
    int n = 0, prea_lunga = 0;
    uint8_t c;
    while (1) {
        if (uart_read_bytes(UART_PORT, &c, 1, pdMS_TO_TICKS(100)) != 1) continue;
        if (c == '\r') continue;
        if (c == '\n') {                                 // sfarsitul liniei: exact UN raspuns
            linie[n] = '\0';
            if (prea_lunga) raspunde("ERR,linie_lunga");
            else if (n > 0) executa(linie);
            n = 0; prea_lunga = 0;
            continue;
        }
        if (n < LINIE_MAX - 1) linie[n++] = (char)c;
        else prea_lunga = 1;
    }
}
