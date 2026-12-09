/*
 * Núcleos cronometrados (C11). Ficam em arquivo próprio, separados de bench.c,
 * para que o compilador não os misture com o código de medição: sem LTO, cada
 * arquivo .c é compilado isoladamente e a chamada ao núcleo é opaca.
 *
 * Os laços usam size_t (tipo sem sinal). Por isso a condição é escrita como
 * "i + 1 < n" em vez de "i < n - 1": com n == 0, a expressão n - 1 daria a volta
 * para SIZE_MAX e o laço acessaria memória inválida.
 */
#include "kernels.h"

void bubble_classic(int32_t *a, size_t n)
{
    for (size_t i = 0; i + 1 < n; i++) {         /* passes i = 0 .. N-2 */
        for (size_t j = 0; j + 1 < n - i; j++) { /* pares j = 0 .. N-i-2 */
            int32_t x = a[j];
            int32_t y = a[j + 1];
            if (x > y) {
                a[j] = y;
                a[j + 1] = x;
            }
        }
    }
}

void bubble_fixed(int32_t *a, size_t n)
{
    for (size_t i = 0; i + 1 < n; i++) {
        for (size_t j = 0; j + 1 < n - i; j++) {
            int32_t x = a[j];
            int32_t y = a[j + 1];
            int32_t b = (int32_t)(x > y); /* em C, x > y já é um int valendo 0 ou 1 */
            int32_t d = (y - x) * b;      /* no domínio, |y - x| <= 2e6: sem estouro */
            a[j] = x + d;                 /* x se b == 0; y se b == 1 */
            a[j + 1] = y - d;             /* y se b == 0; x se b == 1 */
        }
    }
}
