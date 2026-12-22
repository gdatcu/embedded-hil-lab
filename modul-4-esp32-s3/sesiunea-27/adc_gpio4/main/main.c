#include <stdio.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"

#define ADC_GPIO     4          // TP4 prin J3 (ramura C din 3.5)
#define N_CITIRI     64         // cate citiri mediem la fiecare raport
#define PERIOADA_MS  500
#define R1_OHM       56000.0f   // pune aici valorile MASURATE pe covor (3.2)
#define R2_OHM       47000.0f

void app_main(void)
{
    adc_unit_t unit;
    adc_channel_t canal;
    ESP_ERROR_CHECK(adc_oneshot_io_to_channel(ADC_GPIO, &unit, &canal));
    printf("CFG,%d,%d,%d\n", ADC_GPIO, (int)unit + 1, (int)canal);   // asteptat: CFG,4,1,3

    adc_oneshot_unit_handle_t adc;
    adc_oneshot_unit_init_cfg_t ucfg = { .unit_id = unit };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&ucfg, &adc));

    adc_oneshot_chan_cfg_t ccfg = {
        .atten = ADC_ATTEN_DB_12,             // domeniul cel mai larg (~0 ... 2,9-3,1 V)
        .bitwidth = ADC_BITWIDTH_DEFAULT,     // 12 biti
    };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(adc, canal, &ccfg));

    adc_cali_handle_t cali = NULL;
    adc_cali_curve_fitting_config_t kcfg = {
        .unit_id = unit, .chan = canal, .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    int are_cali = (adc_cali_create_scheme_curve_fitting(&kcfg, &cali) == ESP_OK);
    printf("CALI,%d\n", are_cali);           // 1 = calibrarea din fabrica (eFuse) e disponibila

    const float k = R2_OHM / (R1_OHM + R2_OHM);
    uint32_t n = 0;
    while (1) {
        int64_t suma = 0, suma_p = 0;
        for (int i = 0; i < N_CITIRI; i++) {
            int brut;
            ESP_ERROR_CHECK(adc_oneshot_read(adc, canal, &brut));
            suma += brut;
            suma_p += (int64_t)brut * brut;
        }
        float medie = (float)suma / N_CITIRI;
        float sigma = sqrtf((float)suma_p / N_CITIRI - medie * medie);
        int mv_pin = -1;
        if (are_cali) {
            ESP_ERROR_CHECK(adc_cali_raw_to_voltage(cali, (int)lroundf(medie), &mv_pin));
        }
        float mv_in = (mv_pin >= 0) ? mv_pin / k : -1.0f;
        printf("ADC,%lu,%.2f,%.2f,%d,%.0f\n", (unsigned long)n++, medie, sigma, mv_pin, mv_in);
        vTaskDelay(pdMS_TO_TICKS(PERIOADA_MS));
    }
}
