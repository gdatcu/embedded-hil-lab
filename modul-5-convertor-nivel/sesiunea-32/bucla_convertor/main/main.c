#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/ledc.h"
#include "driver/pulse_cnt.h"
#include "driver/uart.h"
#include "esp_timer.h"

#define VERSIUNE   "bucla-1.0"
#define OUT_GPIO   7          // generatorul: spre LV1 (sau direct spre GPIO8, la martor)
#define IN_GPIO    8          // numaratorul: de la LV2
#define UART_PORT  UART_NUM_0
#define LIMITA     30000      // sub limita hardware de 16 biti (32 767)

static pcnt_unit_handle_t s_pcnt;

static void raspunde(const char *t)
{
    uart_write_bytes(UART_PORT, t, strlen(t));
    uart_write_bytes(UART_PORT, "\n", 1);
}

static void initializeaza(void)
{
    ledc_timer_config_t tim = { .speed_mode = LEDC_LOW_SPEED_MODE, .timer_num = LEDC_TIMER_0,
                                .duty_resolution = LEDC_TIMER_4_BIT, .freq_hz = 5000, .clk_cfg = LEDC_AUTO_CLK };
    ESP_ERROR_CHECK(ledc_timer_config(&tim));
    ledc_channel_config_t ch = { .gpio_num = OUT_GPIO, .speed_mode = LEDC_LOW_SPEED_MODE,
                                 .channel = LEDC_CHANNEL_0, .timer_sel = LEDC_TIMER_0, .duty = 8, .hpoint = 0 };
    ESP_ERROR_CHECK(ledc_channel_config(&ch));
    ESP_ERROR_CHECK(ledc_stop(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, 1));      // repaus: linia sus (starea 1)

    // numaratorul hardware are 16 biti: la LIMITA revine la zero. Acumulatorul driverului
    // (accum_count) plus un punct de observare la LIMITA pastreaza totalul peste depasire.
    pcnt_unit_config_t u = { .high_limit = LIMITA, .low_limit = -1, .flags.accum_count = 1 };
    ESP_ERROR_CHECK(pcnt_new_unit(&u, &s_pcnt));
    ESP_ERROR_CHECK(pcnt_unit_add_watch_point(s_pcnt, LIMITA));
    pcnt_chan_config_t c = { .edge_gpio_num = IN_GPIO, .level_gpio_num = -1 };
    pcnt_channel_handle_t chan;
    ESP_ERROR_CHECK(pcnt_new_channel(s_pcnt, &c, &chan));
    ESP_ERROR_CHECK(pcnt_channel_set_edge_action(chan, PCNT_CHANNEL_EDGE_ACTION_INCREASE,   // front urcator: +1
                                                       PCNT_CHANNEL_EDGE_ACTION_HOLD));     // front coborator: nimic
    ESP_ERROR_CHECK(pcnt_unit_enable(s_pcnt));

    ESP_ERROR_CHECK(uart_driver_install(UART_PORT, 1024, 0, 0, NULL, 0));
}

static void cmd_loop(uint32_t f)
{
    char r[96];
    if (f < 1000 || f > 5000000) { raspunde("ERR,arg"); return; }
    ESP_ERROR_CHECK(ledc_set_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0, f));
    uint32_t f_obt = ledc_get_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0);
    ESP_ERROR_CHECK(ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0));    // porneste generatorul
    vTaskDelay(pdMS_TO_TICKS(20));                                             // semnalul se stabilizeaza

    // poarta de masura: ~20 000 de fronturi asteptate, intre 10 ms si 1 s
    uint32_t poarta_ms = 20000ULL * 1000 / f_obt;
    if (poarta_ms < 10) poarta_ms = 10;
    if (poarta_ms > 1000) poarta_ms = 1000;

    ESP_ERROR_CHECK(pcnt_unit_clear_count(s_pcnt));
    int64_t t0 = esp_timer_get_time();
    ESP_ERROR_CHECK(pcnt_unit_start(s_pcnt));
    vTaskDelay(pdMS_TO_TICKS(poarta_ms));
    ESP_ERROR_CHECK(pcnt_unit_stop(s_pcnt));
    int64_t t1 = esp_timer_get_time();                                         // durata REALA a portii
    int primite = 0;
    ESP_ERROR_CHECK(pcnt_unit_get_count(s_pcnt, &primite));
    ESP_ERROR_CHECK(ledc_stop(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, 1));

    uint32_t trimise = (uint32_t)((uint64_t)f_obt * (uint64_t)(t1 - t0) / 1000000ULL);
    snprintf(r, sizeof r, "LOOP,%lu,%lu,%lu,%d,%lld", (unsigned long)f, (unsigned long)f_obt,
             (unsigned long)trimise, primite, (long long)(t1 - t0));
    raspunde(r);
}

static void executa(char *l)
{
    if (strcmp(l, "PING") == 0) raspunde("PONG");
    else if (strcmp(l, "VER?") == 0) raspunde("VER," VERSIUNE);
    else if (strncmp(l, "LOOP ", 5) == 0) cmd_loop((uint32_t)strtoul(l + 5, NULL, 10));
    else raspunde("ERR,cmd");
}

void app_main(void)
{
    initializeaza();
    raspunde("READY," VERSIUNE);
    char linie[64];
    int n = 0, prea_lunga = 0;
    uint8_t c;
    while (1) {
        if (uart_read_bytes(UART_PORT, &c, 1, pdMS_TO_TICKS(100)) != 1) continue;
        if (c == '\r') continue;
        if (c == '\n') {
            linie[n] = '\0';
            if (prea_lunga) raspunde("ERR,linie_lunga");
            else if (n > 0) executa(linie);
            n = 0; prea_lunga = 0;
        } else if (n < (int)sizeof linie - 1) linie[n++] = (char)c;
        else prea_lunga = 1;
    }
}
