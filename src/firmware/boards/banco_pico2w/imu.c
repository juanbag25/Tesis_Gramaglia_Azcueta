/* MPU-6050 del banco por I2C, con la lectura de cada tick por DMA. Ver imu.h. */
#include "imu.h"

#include "hardware/dma.h"
#include "hardware/gpio.h"
#include "hardware/i2c.h"
#include "hardware/irq.h"
#include "pico/stdlib.h"
#include "pines.h"

#define BUS i2c0
#define BUS_HZ 400000u
#define ESPERA_US 1000u /* leer o escribir un registro lleva ~0,1 ms */

static uint8_t bytes[MPU6050_N_DATOS];
static uint canal;
static imu_al_leer_t avisar;
static volatile uint8_t direccion, identidad;

static bool escribir(uint8_t registro, uint8_t valor) {
    const uint8_t orden[] = {registro, valor};
    return i2c_write_timeout_us(BUS, direccion, orden, sizeof orden, false, ESPERA_US) == sizeof orden;
}

static bool leer(uint8_t registro, uint8_t *valor) {
    return i2c_write_timeout_us(BUS, direccion, &registro, 1, true, ESPERA_US) == 1 &&
           i2c_read_timeout_us(BUS, direccion, valor, 1, false, ESPERA_US) == 1;
}

/* Las dos líneas son de colector abierto: soltarlas es ponerlas en alto. */
static void linea(uint pin, bool alto) {
    gpio_set_dir(pin, alto ? GPIO_IN : GPIO_OUT);
    busy_wait_us_32(5);
}

/* Deja el bus libre y el I2C listo. Si el Pico se reinició en medio de una lectura (al grabarlo,
 * por ejemplo), el sensor sigue alimentado y queda reteniendo la línea de datos hasta que le
 * lleguen los pulsos que faltaban. */
static void abrir_bus(void) {
    dma_channel_cleanup(canal);
    gpio_init_mask(1u << PIN_IMU_SDA | 1u << PIN_IMU_SCL);
    gpio_pull_up(PIN_IMU_SDA);
    gpio_pull_up(PIN_IMU_SCL);
    busy_wait_us_32(5);
    for (int i = 0; i < 9 && !gpio_get(PIN_IMU_SDA); i++) {
        linea(PIN_IMU_SCL, false);
        linea(PIN_IMU_SCL, true);
    }
    /* STOP: los datos suben con el reloj en alto. */
    linea(PIN_IMU_SCL, false);
    linea(PIN_IMU_SDA, false);
    linea(PIN_IMU_SCL, true);
    linea(PIN_IMU_SDA, true);

    i2c_init(BUS, BUS_HZ);
    gpio_set_function(PIN_IMU_SDA, GPIO_FUNC_I2C);
    gpio_set_function(PIN_IMU_SCL, GPIO_FUNC_I2C);
}

static bool buscar(void) {
    for (uint8_t d = MPU6050_DIRECCION; d <= MPU6050_DIRECCION + 1; d++) {
        uint8_t id;
        direccion = d;
        if (leer(MPU6050_WHO_AM_I, &id)) {
            identidad = id;
            return id == MPU6050_IDENTIDAD;
        }
    }
    direccion = identidad = 0;
    return false;
}

static bool configurar(void) {
    for (size_t i = 0; i < MPU6050_N_AJUSTES; i++) {
        const mpu6050_ajuste_t *ajuste = &MPU6050_AJUSTES[i];
        uint8_t leido;
        if (!escribir(ajuste->registro, ajuste->valor) || !leer(ajuste->registro, &leido) ||
            leido != ajuste->valor) {
            return false;
        }
    }

    dma_channel_config c = dma_channel_get_default_config(canal);
    channel_config_set_transfer_data_size(&c, DMA_SIZE_8);
    channel_config_set_read_increment(&c, false);
    channel_config_set_write_increment(&c, true);
    channel_config_set_dreq(&c, i2c_get_dreq(BUS, false));
    dma_channel_configure(canal, &c, bytes, &i2c_get_hw(BUS)->data_cmd, MPU6050_N_DATOS, false);
    dma_channel_set_irq1_enabled(canal, true);
    return true;
}

static void lectura_completa(void) {
    dma_channel_acknowledge_irq1(canal);
    mpu6050_lectura_t lectura;
    avisar(mpu6050_convertir(bytes, &lectura) ? &lectura : NULL);
}

bool imu_iniciar(imu_al_leer_t al_leer) {
    avisar = al_leer;
    canal = (uint)dma_claim_unused_channel(true);
    irq_set_exclusive_handler(DMA_IRQ_1, lectura_completa);
    irq_set_enabled(DMA_IRQ_1, true);

    abrir_bus();
    /* El reset deja los valores de fábrica: el sensor puede venir configurado por otro firmware. */
    if (!buscar() || !escribir(MPU6050_PWR_MGMT_1, MPU6050_REINICIAR)) {
        return false;
    }
    sleep_ms(100);
    if (!configurar()) {
        return false;
    }
    sleep_ms(50); /* el giro tarda 30 ms en arrancar */
    return true;
}

bool imu_recuperar(void) {
    abrir_bus();
    return buscar() && configurar();
}

void imu_pedir(void) {
    dma_channel_set_write_addr(canal, bytes, true); /* la cantidad se recarga sola */

    /* Las 15 órdenes entran juntas en la FIFO de 16: escribir el número de registro, y con un
     * nuevo START leer los 14 bytes de corrido. La dirección ya quedó puesta al configurar. */
    i2c_hw_t *hw = i2c_get_hw(BUS);
    hw->data_cmd = MPU6050_ACCEL_XOUT_H;
    for (uint i = 0; i < MPU6050_N_DATOS; i++) {
        hw->data_cmd = I2C_IC_DATA_CMD_CMD_BITS | (i == 0 ? I2C_IC_DATA_CMD_RESTART_BITS : 0) |
                       (i == MPU6050_N_DATOS - 1 ? I2C_IC_DATA_CMD_STOP_BITS : 0);
    }
}

uint8_t imu_direccion(void) {
    return direccion;
}

uint8_t imu_identidad(void) {
    return identidad;
}
