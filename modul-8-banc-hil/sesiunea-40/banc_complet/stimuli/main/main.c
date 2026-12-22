#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_timer.h"
#include "esp_random.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "esp_mac.h"

#define VERSIUNE      "stimuli-1.1"
#define BTN_OUT       17        // spre nodul butonului DUT (GPIO6), prin 1 kOhm; open-drain
#define EN_OUT        18        // spre EN-ul DUT, prin 1 kOhm; open-drain
#define UART_PORT     UART_NUM_0
#define LINIE_MAX     64
#define MS_MAX        2000      // cea mai lunga apasare (task watchdog-ul are cateva secunde)
#define SARITURI_MAX  8

static void raspunde(const char *text)             // fiecare raspuns = o linie (4.5)
{
    uart_write_bytes(UART_PORT, text, strlen(text));
    uart_write_bytes(UART_PORT, "\n", 1);
}

static void asteapta_us(int64_t us)                // precizie de microsecunde, NU de tick (10 ms)
{
    int64_t fin = esp_timer_get_time() + us;
    while (fin - esp_timer_get_time() > 15000) vTaskDelay(1);   // departe de final: cedam procesorul
    while (esp_timer_get_time() < fin) { }                       // ultimele <= 15 ms: asteptare activa
}

static void sarituri(int pin, int n)               // contactul care ricoseaza (4.3)
{
    for (int k = 0; k < n; k++) {
        gpio_set_level(pin, 0); esp_rom_delay_us(300 + esp_random() % 700);   // atins 0,3 ... 1 ms
        gpio_set_level(pin, 1); esp_rom_delay_us(200 + esp_random() % 600);   // desprins 0,2 ... 0,8 ms
    }
}

static int numere(const char *a, long *v, int max) // "100 3" -> {100, 3}, intoarce cate; -1 la eroare
{
    int n = 0;
    char *e;
    while (n < max) {
        v[n] = strtol(a, &e, 10);
        if (e == a) return -1;
        n++;
        if (*e == '\0') return n;
        if (*e != ' ') return -1;
        a = e + 1;
    }
    return -1;
}

static void executa(char *linie)
{
    char r[64];
    long v[2];
    if (strcmp(linie, "PING") == 0)       raspunde("PONG");
    else if (strcmp(linie, "VER?") == 0) { snprintf(r, sizeof r, "VER,%s", VERSIUNE); raspunde(r); }
    else if (strcmp(linie, "ID?") == 0) {             // identitatea placii: adresa MAC din eFuse (8.2)
        uint8_t mac[6];
        esp_read_mac(mac, ESP_MAC_WIFI_STA);
        snprintf(r, sizeof r, "ID,%02x:%02x:%02x:%02x:%02x:%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
        raspunde(r);
    }
    else if (strcmp(linie, "NOD?") == 0) { snprintf(r, sizeof r, "NOD,%d", gpio_get_level(BTN_OUT)); raspunde(r); }
    else if (strncmp(linie, "HOLD ", 5) == 0) {           // HOLD 1 = tine apasat, HOLD 0 = elibereaza
        if (numere(linie + 5, v, 1) == 1 && (v[0] == 0 || v[0] == 1)) {
            gpio_set_level(BTN_OUT, !v[0]);
            snprintf(r, sizeof r, "OK,HOLD,%ld", v[0]); raspunde(r);
        } else raspunde("ERR,arg");
    }
    else if (strncmp(linie, "PRESS ", 6) == 0) {          // PRESS ms [sarituri]
        int n = numere(linie + 6, v, 2);
        if (n == 1) v[1] = 0;
        if (n >= 1 && v[0] >= 1 && v[0] <= MS_MAX && v[1] >= 0 && v[1] <= SARITURI_MAX) {
            sarituri(BTN_OUT, (int)v[1]);
            gpio_set_level(BTN_OUT, 0);                    // apasarea propriu-zisa
            asteapta_us((int64_t)v[0] * 1000);
            gpio_set_level(BTN_OUT, 1);                    // eliberarea
            if (v[1] > 0) {
                esp_rom_delay_us(200 + esp_random() % 600);
                sarituri(BTN_OUT, (int)v[1]);              // si la eliberare contactul ricoseaza
            }
            snprintf(r, sizeof r, "OK,PRESS,%ld,%ld", v[0], v[1]); raspunde(r);
        } else raspunde("ERR,arg");
    }
    else if (strncmp(linie, "RSTDUT ", 7) == 0) {         // RSTDUT ms: tine EN-ul DUT-ului jos
        if (numere(linie + 7, v, 1) == 1 && v[0] >= 10 && v[0] <= 1000) {
            gpio_set_level(EN_OUT, 0);
            asteapta_us((int64_t)v[0] * 1000);
            gpio_set_level(EN_OUT, 1);
            snprintf(r, sizeof r, "OK,RSTDUT,%ld", v[0]); raspunde(r);
        } else raspunde("ERR,arg");
    }
    else raspunde("ERR,cmd");
}

static void initializeaza(void)
{
    gpio_set_level(BTN_OUT, 1);                    // nivelul de iesire INAINTE de a activa iesirea: eliberat
    gpio_set_level(EN_OUT, 1);
    gpio_config_t o = { .pin_bit_mask = (1ULL << BTN_OUT) | (1ULL << EN_OUT),
                        .mode = GPIO_MODE_INPUT_OUTPUT_OD,     // open-drain + citim nodul (NOD?)
                        .pull_up_en = GPIO_PULLUP_DISABLE, .pull_down_en = GPIO_PULLDOWN_DISABLE };
    ESP_ERROR_CHECK(gpio_config(&o));
    ESP_ERROR_CHECK(uart_driver_install(UART_PORT, 1024, 0, 0, NULL, 0));
}

void app_main(void)
{
    initializeaza();
    char r[48];
    snprintf(r, sizeof r, "READY,%s,%d", VERSIUNE, (int)esp_reset_reason());
    raspunde(r);

    char linie[LINIE_MAX];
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
            continue;
        }
        if (n < LINIE_MAX - 1) linie[n++] = (char)c;
        else prea_lunga = 1;
    }
}
