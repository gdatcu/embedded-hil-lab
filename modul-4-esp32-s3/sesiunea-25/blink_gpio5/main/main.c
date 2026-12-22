#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_timer.h"

#define LED_GPIO    GPIO_NUM_5   // ramura A din montajul 3.5
#define PERIOADA_MS 500          // cat sta aprins si cat sta stins

static const char *TAG = "blink";

void app_main(void)
{
    gpio_reset_pin(LED_GPIO);                        // pinul intr-o stare cunoscuta
    gpio_set_direction(LED_GPIO, GPIO_MODE_OUTPUT);  // iesire push-pull

    ESP_LOGI(TAG, "pornit: LED pe GPIO%d, %d ms aprins / %d ms stins",
             LED_GPIO, PERIOADA_MS, PERIOADA_MS);

    uint32_t ciclu = 0;
    int stare = 0;
    while (1) {
        stare = !stare;                              // 0 -> 1 -> 0 ...
        gpio_set_level(LED_GPIO, stare);
        int64_t t_us = esp_timer_get_time();         // microsecunde de la pornire
        printf("LED,%lu,%d,%lld\n", (unsigned long)ciclu, stare, (long long)t_us);
        if (!stare) {
            ciclu++;
        }
        vTaskDelay(pdMS_TO_TICKS(PERIOADA_MS));      // cedeaza procesorul, nu asteapta in gol
    }
}
