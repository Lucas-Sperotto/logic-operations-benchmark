// Núcleos cronometrados (C++17), em unidade de tradução separada de bench.cpp
// para que, sem LTO, a chamada ao núcleo seja opaca ao código de medição.
// Mesma estrutura do C: ponteiro + tamanho e condições "i + 1 < n" (n é sem sinal).
#include "kernels.hpp"

namespace lob {

void bubble_classic(std::int32_t* a, std::size_t n) {
    for (std::size_t i = 0; i + 1 < n; ++i) {          // passes i = 0 .. N-2
        for (std::size_t j = 0; j + 1 < n - i; ++j) {  // pares j = 0 .. N-i-2
            const std::int32_t x = a[j];
            const std::int32_t y = a[j + 1];
            if (x > y) {
                a[j] = y;
                a[j + 1] = x;
            }
        }
    }
}

void bubble_fixed(std::int32_t* a, std::size_t n) {
    for (std::size_t i = 0; i + 1 < n; ++i) {
        for (std::size_t j = 0; j + 1 < n - i; ++j) {
            const std::int32_t x = a[j];
            const std::int32_t y = a[j + 1];
            // Em C++, x > y é bool; a conversão para 0/1 é uma promoção implícita.
            const std::int32_t b = static_cast<std::int32_t>(x > y);
            const std::int32_t d = (y - x) * b;  // no domínio, |y - x| <= 2e6
            a[j] = x + d;
            a[j + 1] = y - d;
        }
    }
}

}  // namespace lob
