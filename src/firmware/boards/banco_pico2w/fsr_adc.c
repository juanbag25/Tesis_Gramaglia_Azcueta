/* FSR del banco por el ADC, con DMA a un anillo. Ver fsr_adc.h. */
#include "fsr_adc.h"

#include "fsr.h"
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "pines.h"

#define SENSORES 2u /* en el anillo quedan en el orden de los canales del ADC: punta y talón */
#define LECTURAS_HZ 1000u
#define ANILLO_BITS 7u /* 2^7 bytes: 32 lecturas de cada sensor, y alcanzaba con 11 */
#define LARGO ((1u << ANILLO_BITS) / sizeof(uint16_t))

static volatile uint16_t anillo[LARGO] __attribute__((aligned(1u << ANILLO_BITS)));
static uint canal;

/* Arranca por la punta y desde el principio del anillo: las posiciones pares son de la punta y
 * las impares del talón. */
static void arrancar(void) {
    adc_run(false);
    dma_channel_cleanup(canal);
    adc_fifo_drain();
    hw_set_bits(&adc_hw->fcs, ADC_FCS_OVER_BITS); /* se borra escribiendo un 1 */
    adc_select_input(ADC_FSR_PUNTA);

    dma_channel_config c = dma_channel_get_default_config(canal);
    channel_config_set_transfer_data_size(&c, DMA_SIZE_16);
    channel_config_set_read_increment(&c, false);
    channel_config_set_write_increment(&c, true);
    channel_config_set_ring(&c, true, ANILLO_BITS);
    channel_config_set_dreq(&c, DREQ_ADC);
    dma_channel_configure(canal, &c, anillo, &adc_hw->fifo, dma_encode_endless_transfer_count(), true);

    /* El período es 1 + divisor. Escribirlo reinicia la cuenta: las conversiones salen a partir de acá. */
    adc_set_clkdiv((float)clock_get_hz(clk_adc) / (LECTURAS_HZ * SENSORES) - 1);
    adc_run(true);
}

void fsr_adc_iniciar(void) {
    adc_init();
    adc_gpio_init(PIN_FSR_PUNTA);
    adc_gpio_init(PIN_FSR_TALON);
    adc_set_round_robin(1u << ADC_FSR_PUNTA | 1u << ADC_FSR_TALON);
    adc_fifo_setup(true, true, 1, false, false); /* cada lectura le avisa al DMA */
    canal = (uint)dma_claim_unused_channel(true);
    arrancar();
}

void fsr_adc_leer(uint16_t fsr[MUESTRA_N_FSR]) {
    /* Si alguna vez se llenó la FIFO, se perdió una lectura y desde ahí la punta y el talón
     * estarían cambiados sin que se note. */
    if (adc_hw->fcs & ADC_FCS_OVER_BITS) {
        arrancar();
    }
    const size_t siguiente = (dma_hw->ch[canal].write_addr - (uintptr_t)anillo) / sizeof anillo[0];
    fsr_decimar(anillo, LARGO, siguiente, SENSORES, fsr);
}
