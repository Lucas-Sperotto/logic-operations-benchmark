// Núcleos CLASSIC e FIXED do Bubble Sort sem parada antecipada (C++17).
// Contrato e domínio: docs/CONTRATO.md; modelo de operações: operacoes.md.
#ifndef LOB_KERNELS_HPP
#define LOB_KERNELS_HPP

#include <cstddef>
#include <cstdint>

namespace lob {

constexpr std::int32_t kMinValue = -1000000;
constexpr std::int32_t kMaxValue = 1000000;
constexpr std::int32_t kMaxN = 1000000;

// Troca condicional: escreve somente quando a[j] > a[j+1].
void bubble_classic(std::int32_t* a, std::size_t n);

// Comparação-troca aritmética: duas escritas por par, sem desvio no fonte.
void bubble_fixed(std::int32_t* a, std::size_t n);

}  // namespace lob

#endif  // LOB_KERNELS_HPP
