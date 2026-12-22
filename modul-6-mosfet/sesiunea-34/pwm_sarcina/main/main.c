#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/ledc.h"

#define SIG_GPIO   18                   // spre SIG al modulului MOSFET
#define BITI       10                   // rezolutie: 1024 de trepte
#define PAS_MS     10000                // 10 s pe fiecare pas: timp pentru UT139C

typedef struct { uint32_t f_hz; uint32_t duty_pct; } pas_t;

static const pas_t PASI[] = {
    { 1000, 0 }, { 1000, 25 }, { 1000, 50 }, { 1000, 75 }, { 1000, 100 },
    { 20000, 25 }, { 20000, 50 }, { 20000, 75 }, { 1000, 0 },
};

void app_main(void)
{
    ledc_timer_config_t timer = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .timer_num = LEDC_TIMER_0,
        .duty_resolution = BITI,
        .freq_hz = PASI[0].f_hz,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_ERROR_CHECK(ledc_timer_config(&timer));

    ledc_channel_config_t canal = {
        .gpio_num = SIG_GPIO,
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = LEDC_CHANNEL_0,
        .timer_sel = LEDC_TIMER_0,
        .duty = 0,                          // pornim cu sarcina oprita
        .hpoint = 0,
    };
    ESP_ERROR_CHECK(ledc_channel_config(&canal));

    const int n = sizeof PASI / sizeof PASI[0];
    for (int i = 0;; i = (i + 1) % n) {
        uint32_t cnt = (PASI[i].duty_pct * (1u << BITI)) / 100;   // 100 % = 1024
        ESP_ERROR_CHECK(ledc_set_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0, PASI[i].f_hz));
        ESP_ERROR_CHECK(ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, cnt));
        ESP_ERROR_CHECK(ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0));
        printf("PWM,%d,%lu,%lu,%lu,%lu\n", i + 1,
               (unsigned long)PASI[i].f_hz,
               (unsigned long)ledc_get_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0),
               (unsigned long)PASI[i].duty_pct, (unsigned long)cnt);
        vTaskDelay(pdMS_TO_TICKS(PAS_MS));
    }
}
