#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_timer.h"

#define LED_GPIO        GPIO_NUM_5   // ramura A (4.2)
#define BTN_GPIO        GPIO_NUM_6   // ramura B, prin J2
#define PULLUP_INTERN   0            // 0 = doar R_pu extern (10 k); 1 = si cel intern (~45 k)
#define PERIOADA_MS     10           // o citire la fiecare tick (100 Hz -> 10 ms)
#define PRAG            3            // 3 citiri identice consecutive = 30 ms

static volatile uint32_t s_fronturi = 0;   // scris in ISR, citit in task

static void isr_buton(void *arg)           // ruleaza la FIECARE front, foarte scurt
{
    s_fronturi++;
}

void app_main(void)
{
    gpio_config_t led = {
        .pin_bit_mask = 1ULL << LED_GPIO,
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_config(&led);

    gpio_config_t btn = {
        .pin_bit_mask = 1ULL << BTN_GPIO,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = PULLUP_INTERN ? GPIO_PULLUP_ENABLE : GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_ANYEDGE,          // ambele fronturi, ca sa numaram vibratia
    };
    gpio_config(&btn);
    gpio_install_isr_service(0);
    gpio_isr_handler_add(BTN_GPIO, isr_buton, NULL);

    int stabil = gpio_get_level(BTN_GPIO);       // starea de pornire, citita o data
    int contor = 0, led_on = 0;
    uint32_t apasari = 0;
    printf("START,%d,%d\n", stabil, PULLUP_INTERN);

    while (1) {
        int brut = gpio_get_level(BTN_GPIO);
        if (brut != stabil) {
            if (++contor >= PRAG) {              // aceeasi valoare noua de PRAG ori la rand
                stabil = brut;
                contor = 0;
                if (stabil == 0) {               // apasare confirmata (pull-up: apasat = 0)
                    apasari++;
                    led_on = !led_on;
                    gpio_set_level(LED_GPIO, led_on);
                }
                printf("BTN,%lu,%d,%lu,%lld\n", (unsigned long)apasari, stabil,
                       (unsigned long)s_fronturi, (long long)esp_timer_get_time());
            }
        } else {
            contor = 0;                          // vibratie: o citire izolata se ignora
        }
        vTaskDelay(pdMS_TO_TICKS(PERIOADA_MS));
    }
}
