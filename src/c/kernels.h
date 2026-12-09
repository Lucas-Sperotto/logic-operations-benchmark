/*
 * Núcleos CLASSIC e FIXED do Bubble Sort sem parada antecipada (C11).
 * Contrato e domínio: docs/CONTRATO.md; modelo de operações: operacoes.md.
 */
#ifndef LOB_KERNELS_H
#define LOB_KERNELS_H

#include <stddef.h>
#include <stdint.h>

/* Domínio dos valores e tamanho máximo do vetor (iguais em todas as linguagens). */
#define LOB_MIN_VALUE (-1000000)
#define LOB_MAX_VALUE 1000000
#define LOB_MAX_N 1000000

/* Troca condicional: escreve somente quando a[j] > a[j+1]. */
void bubble_classic(int32_t *a, size_t n);

/* Comparação-troca aritmética: duas escritas por par, sem desvio no fonte. */
void bubble_fixed(int32_t *a, size_t n);

#endif /* LOB_KERNELS_H */
