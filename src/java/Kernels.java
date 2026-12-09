/**
 * Núcleos CLASSIC e FIXED do Bubble Sort sem parada antecipada (Java 11+).
 * Contrato e domínio: docs/CONTRATO.md; modelo de operações: operacoes.md.
 *
 * Em Java, int tem sempre 32 bits com complemento de dois e o estouro "dá a
 * volta" (não é comportamento indefinido como em C/C++). Cada acesso a a[j]
 * tem verificação de limites, que o compilador JIT pode ou não eliminar.
 */
final class Kernels {
    private Kernels() {
    }

    /** Troca condicional: escreve somente quando a[j] > a[j+1]. */
    static void classic(int[] a, int n) {
        for (int i = 0; i < n - 1; i++) {          // passes i = 0 .. N-2
            for (int j = 0; j < n - i - 1; j++) {  // pares j = 0 .. N-i-2
                int x = a[j];
                int y = a[j + 1];
                if (x > y) {
                    a[j] = y;
                    a[j + 1] = x;
                }
            }
        }
    }

    /** Comparação-troca aritmética: duas escritas por par, sem desvio de troca no fonte. */
    static void fixed(int[] a, int n) {
        for (int i = 0; i < n - 1; i++) {
            for (int j = 0; j < n - i - 1; j++) {
                int x = a[j];
                int y = a[j + 1];
                // Java não converte boolean em int: a expressão condicional é a
                // forma documentada em operacoes.md (o JIT decide a instrução).
                int b = (x > y) ? 1 : 0;
                int d = (y - x) * b;
                a[j] = x + d;
                a[j + 1] = y - d;
            }
        }
    }
}
