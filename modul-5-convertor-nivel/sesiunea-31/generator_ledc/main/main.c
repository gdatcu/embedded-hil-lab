#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/ledc.h"

#define OUT_GPIO   7                    // spre LV1 al convertorului
#define PAS_MS     10000                // 10 s pe fiecare frecventa: timp pentru UT139C

static const uint32_t FRECVENTE[] = { 5000, 10000, 100000, 500000, 1000000, 2000000 };

void app_main(void)
{
    ledc_timer_config_t timer = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .timer_num = LEDC_TIMER_0,
        .duty_resolution = LEDC_TIMER_4_BIT,   // 16 trepte: destul pentru 50 % si permite pana la MHz
        .freq_hz = FRECVENTE[0],
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_ERROR_CHECK(ledc_timer_config(&timer));

    ledc_channel_config_t canal = {
        .gpio_num = OUT_GPIO,
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = LEDC_CHANNEL_0,
        .timer_sel = LEDC_TIMER_0,
        .duty = 8,                             // 8 din 16 = 50 %
        .hpoint = 0,
    };
    ESP_ERROR_CHECK(ledc_channel_config(&canal));

    const int n = sizeof FRECVENTE / sizeof FRECVENTE[0];
    for (int i = 0;; i = (i + 1) % n) {
        ESP_ERROR_CHECK(ledc_set_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0, FRECVENTE[i]));
        printf("GEN,%lu,%lu\n", (unsigned long)FRECVENTE[i],
               (unsigned long)ledc_get_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0));
        vTaskDelay(pdMS_TO_TICKS(PAS_MS));
    }
}
