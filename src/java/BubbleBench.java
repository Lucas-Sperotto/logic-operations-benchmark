import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * bubble_bench (Java 11+) — implementação Java do contrato lob-bench/1.
 *
 * <pre>
 * Uso (docs/CONTRATO.md):
 *   java -cp build/java BubbleBench --kernel classic|fixed --input ARQ [--warmup W] [--repetitions R] [--output ARQ]
 *   java -cp build/java BubbleBench --info
 *   java -cp build/java BubbleBench --self-test
 * Compilação:
 *   javac -d build/java src/java/BubbleBench.java src/java/Kernels.java
 * </pre>
 *
 * Fases de cada repetição: alocação (new int[n], que a JVM sempre zera) ->
 * inicialização (System.arraycopy) -> ORDENAÇÃO (métrica do protocolo) ->
 * validação (Arrays.equals com o oráculo) -> liberação: não existe liberação
 * explícita em Java; o coletor de lixo decide quando recuperar a memória, por
 * isso free_ns fica vazio. Relógio: System.nanoTime().
 */
public final class BubbleBench {
    static final String CONTRACT = "lob-bench/1";
    static final int MIN_VALUE = -1_000_000;
    static final int MAX_VALUE = 1_000_000;
    static final int MAX_N = 1_000_000;
    static final int EXIT_INVALID_RESULT = 1;
    static final int EXIT_USAGE = 2;
    static final int EXIT_IO = 3;
    static final int MAX_REPEAT = 1000;

    private BubbleBench() {
    }

    /** Erro com código de saída do contrato. */
    static final class Failure extends Exception {
        private static final long serialVersionUID = 1L;
        final int code;
        final boolean showUsage;

        Failure(int code, String message, boolean showUsage) {
            super(message);
            this.code = code;
            this.showUsage = showUsage;
        }
    }

    static final class Options {
        String kernel;
        String input;
        String output;
        int warmup = 0;
        int repetitions = 1;
    }

    // ------------------------------------------------------ leitura estrita

    static final int TOKEN_OK = 0;
    static final int TOKEN_EOF = 1;
    static final int TOKEN_BAD = 2;
    static final int TOKEN_RANGE = 3;

    /** Percorre os bytes do arquivo token a token, com as regras do contrato. */
    static final class Tokenizer {
        private final byte[] data;
        private int pos;
        int value;

        Tokenizer(byte[] data) {
            this.data = data;
        }

        static boolean isSpace(int c) {
            return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == 0x0b || c == 0x0c;
        }

        private int next() {
            return pos < data.length ? (data[pos++] & 0xff) : -1;
        }

        int read(boolean allowNegative, int limit) {
            int c;
            do {
                c = next();
            } while (c != -1 && isSpace(c));
            if (c == -1) {
                return TOKEN_EOF;
            }
            boolean negative = false;
            if (c == '-' && allowNegative) {
                negative = true;
                c = next();
            }
            if (c == -1 || c < '0' || c > '9') {
                return TOKEN_BAD;
            }
            long v = 0;
            boolean tooBig = false;
            while (c != -1 && !isSpace(c)) {
                if (c < '0' || c > '9') {
                    return TOKEN_BAD;
                }
                if (!tooBig) {
                    v = v * 10 + (c - '0');
                    tooBig = v > limit;
                }
                c = next();
            }
            if (tooBig) {
                return TOKEN_RANGE;
            }
            value = (int) (negative ? -v : v);
            return TOKEN_OK;
        }
    }

    static int[] loadInput(String path) throws Failure {
        byte[] data;
        try {
            data = Files.readAllBytes(Paths.get(path));
        } catch (NoSuchFileException e) {
            throw new Failure(EXIT_IO, "não foi possível abrir " + path, false);
        } catch (IOException e) {
            throw new Failure(EXIT_IO, "falha de leitura em " + path + ": " + e.getMessage(), false);
        }
        Tokenizer in = new Tokenizer(data);
        int r = in.read(false, MAX_N);
        if (r == TOKEN_EOF) {
            throw new Failure(EXIT_USAGE, "arquivo vazio: N ausente", false);
        } else if (r == TOKEN_BAD) {
            throw new Failure(EXIT_USAGE, "N inválido", false);
        } else if (r == TOKEN_RANGE) {
            throw new Failure(EXIT_USAGE, "N fora do intervalo [0, " + MAX_N + "]", false);
        }
        int n = in.value;
        int[] values = new int[n];
        for (int k = 0; k < n; k++) {
            r = in.read(true, MAX_VALUE);
            if (r == TOKEN_EOF) {
                throw new Failure(EXIT_USAGE, "esperados " + n + " valores, encontrados " + k, false);
            } else if (r == TOKEN_BAD) {
                throw new Failure(EXIT_USAGE, "valor inválido na posição " + (k + 1), false);
            } else if (r == TOKEN_RANGE) {
                throw new Failure(EXIT_USAGE, "valor fora do intervalo [" + MIN_VALUE + ", " + MAX_VALUE
                        + "] na posição " + (k + 1), false);
            }
            values[k] = in.value;
        }
        if (in.read(true, MAX_VALUE) != TOKEN_EOF) {
            throw new Failure(EXIT_USAGE, "valores excedentes: esperados " + n, false);
        }
        return values;
    }

    static void writeOutput(String path, int[] a) throws Failure {
        StringBuilder sb = new StringBuilder(a.length * 9 + 16);
        sb.append(a.length).append('\n');
        for (int v : a) {
            sb.append(v).append('\n');
        }
        try {
            Files.write(Paths.get(path), sb.toString().getBytes(StandardCharsets.US_ASCII));
        } catch (IOException e) {
            throw new Failure(EXIT_IO, "falha ao gravar " + path + ": " + e.getMessage(), false);
        }
    }

    // ----------------------------------------------------------- argumentos

    static int parseCount(String text, int min, int max) {
        if (text.isEmpty()) {
            return -1;
        }
        long v = 0;
        for (int k = 0; k < text.length(); k++) {
            char ch = text.charAt(k);
            if (ch < '0' || ch > '9') {
                return -1;
            }
            v = v * 10 + (ch - '0');
            if (v > max) {
                return -1;
            }
        }
        return v < min ? -1 : (int) v;
    }

    static Options parseArgs(String[] args) throws Failure {
        Options opt = new Options();
        boolean seenWarmup = false;
        boolean seenReps = false;
        for (int i = 0; i < args.length; i += 2) {
            String name = args[i];
            if (i + 1 >= args.length) {
                throw new Failure(EXIT_USAGE, "falta o valor de " + name, true);
            }
            String value = args[i + 1];
            if (name.equals("--kernel") && opt.kernel == null) {
                if (!value.equals("classic") && !value.equals("fixed")) {
                    throw new Failure(EXIT_USAGE, "--kernel deve ser classic ou fixed", true);
                }
                opt.kernel = value;
            } else if (name.equals("--input") && opt.input == null) {
                opt.input = value;
            } else if (name.equals("--output") && opt.output == null) {
                opt.output = value;
            } else if (name.equals("--warmup") && !seenWarmup) {
                opt.warmup = parseCount(value, 0, MAX_REPEAT);
                if (opt.warmup < 0) {
                    throw new Failure(EXIT_USAGE, "--warmup deve ser inteiro em [0, " + MAX_REPEAT + "]", true);
                }
                seenWarmup = true;
            } else if (name.equals("--repetitions") && !seenReps) {
                opt.repetitions = parseCount(value, 1, MAX_REPEAT);
                if (opt.repetitions < 0) {
                    throw new Failure(EXIT_USAGE, "--repetitions deve ser inteiro em [1, " + MAX_REPEAT + "]", true);
                }
                seenReps = true;
            } else {
                throw new Failure(EXIT_USAGE, "opção desconhecida ou repetida: " + name, true);
            }
        }
        if (opt.kernel == null || opt.input == null) {
            throw new Failure(EXIT_USAGE, "--kernel e --input são obrigatórios", true);
        }
        return opt;
    }

    // ------------------------------------------------------------- execução

    static int run(Options opt) throws Failure {
        final int[] original = loadInput(opt.input);
        final int n = original.length;
        final int[] oracle = original.clone();
        Arrays.sort(oracle); // oráculo: fora da medição
        final boolean useFixed = opt.kernel.equals("fixed");
        final int total = opt.warmup + opt.repetitions;
        boolean anyInvalid = false;

        emit("phase,repetition,alloc_ns,init_ns,sort_ns,validate_ns,free_ns,status");
        for (int r = 0; r < total; r++) {
            boolean warm = r < opt.warmup;
            int rep = warm ? r + 1 : r - opt.warmup + 1;

            long a0 = System.nanoTime(); // 1. alocação (a JVM zera o vetor)
            int[] work = new int[n];
            long a1 = System.nanoTime();

            long i0 = System.nanoTime(); // 2. inicialização: cópia nova da mesma entrada
            System.arraycopy(original, 0, work, 0, n);
            long i1 = System.nanoTime();

            long s0 = System.nanoTime(); // 3. ordenação: única região do protocolo
            if (useFixed) {
                Kernels.fixed(work, n);
            } else {
                Kernels.classic(work, n);
            }
            long s1 = System.nanoTime();

            long v0 = System.nanoTime(); // 4. validação do vetor inteiro
            boolean valid = Arrays.equals(work, oracle);
            long v1 = System.nanoTime();
            anyInvalid |= !valid;

            if (!warm && rep == opt.repetitions && opt.output != null) {
                writeOutput(opt.output, work); // fora de todas as fases
            }
            work = null; // 5. liberação: não há free explícito; free_ns fica vazio

            emit((warm ? "warmup" : "measure") + "," + rep + "," + (a1 - a0) + "," + (i1 - i0) + ","
                    + (s1 - s0) + "," + (v1 - v0) + ",," + (valid ? "ok" : "invalid"));
        }
        return anyInvalid ? EXIT_INVALID_RESULT : 0;
    }

    /** Escreve uma linha com '\n' (independente do sistema) e esvazia o buffer. */
    static void emit(String line) {
        System.out.print(line);
        System.out.print('\n');
        System.out.flush();
    }

    // ------------------------------------------------------------ self-test

    static boolean checkVector(int[] v) {
        int[] expected = v.clone();
        Arrays.sort(expected);
        int[] a = v.clone();
        int[] b = v.clone();
        Kernels.classic(a, a.length);
        Kernels.fixed(b, b.length);
        return Arrays.equals(a, expected) && Arrays.equals(b, expected);
    }

    static long enumerate(int[] alphabet, int minLen, int maxLen) {
        long count = 0;
        int k = alphabet.length;
        for (int len = minLen; len <= maxLen; len++) {
            int[] digit = new int[len];
            int[] v = new int[len];
            while (true) {
                for (int p = 0; p < len; p++) {
                    v[p] = alphabet[digit[p]];
                }
                if (!checkVector(v)) {
                    System.err.println("erro: self-test falhou para um vetor de tamanho " + len);
                    return -1;
                }
                count++;
                int p = 0; // incrementa o "odômetro" na base k
                while (p < len && ++digit[p] == k) {
                    digit[p++] = 0;
                }
                if (p == len) {
                    break;
                }
            }
        }
        return count;
    }

    static int selfTest() {
        long a = enumerate(new int[] {-1, 0, 1}, 0, 7);
        long b = a < 0 ? -1 : enumerate(new int[] {MIN_VALUE, -1, 0, 1, MAX_VALUE}, 0, 5);
        long c = b < 0 ? -1 : enumerate(new int[] {0, 1}, 8, 12);
        if (c < 0) {
            return EXIT_INVALID_RESULT;
        }
        emit("self-test ok: " + (a + b + c) + " vetores por kernel");
        return 0;
    }

    // ----------------------------------------------------------------- info

    static String json(String s) {
        if (s == null) {
            return "null";
        }
        StringBuilder sb = new StringBuilder("\"");
        for (char ch : s.toCharArray()) {
            if (ch == '"' || ch == '\\') {
                sb.append('\\').append(ch);
            } else if (ch < 0x20) {
                sb.append(String.format("\\u%04x", (int) ch));
            } else {
                sb.append(ch);
            }
        }
        return sb.append('"').toString();
    }

    /** Remove valores de -D e caminhos de agentes (podem conter dados pessoais ou segredos). */
    static String sanitizeJvmArgument(String arg) {
        int eq = arg.indexOf('=');
        if (arg.startsWith("-D") && eq > 0) {
            return arg.substring(0, eq + 1) + "<omitido>";
        }
        if (arg.startsWith("-javaagent:") || arg.startsWith("-agentpath:") || arg.startsWith("-Xbootclasspath")) {
            int colon = arg.indexOf(':');
            return (colon > 0 ? arg.substring(0, colon + 1) : arg) + "<omitido>";
        }
        return arg;
    }

    static int printInfo() {
        List<String> args = new ArrayList<>();
        for (String arg : ManagementFactory.getRuntimeMXBean().getInputArguments()) {
            args.add(json(sanitizeJvmArgument(arg)));
        }
        emit("{\"contract\":\"" + CONTRACT + "\",\"language\":\"Java\",\"value_type\":\"int\","
                + "\"index_type\":\"int\",\"timer\":\"System.nanoTime\",\"timer_resolution_ns\":null,"
                + "\"java_version\":" + json(System.getProperty("java.version"))
                + ",\"java_vendor\":" + json(System.getProperty("java.vendor"))
                + ",\"vm_name\":" + json(System.getProperty("java.vm.name"))
                + ",\"vm_version\":" + json(System.getProperty("java.vm.version"))
                + ",\"vm_info\":" + json(System.getProperty("java.vm.info"))
                + ",\"jvm_arguments\":[" + String.join(",", args) + "],\"optimized\":null}");
        return 0;
    }

    static void usage() {
        System.err.println("uso: java -cp build/java BubbleBench --kernel classic|fixed --input ARQ "
                + "[--warmup W] [--repetitions R] [--output ARQ]");
        System.err.println("     java -cp build/java BubbleBench --info | --self-test");
    }

    static int dispatch(String[] args) throws Failure {
        if (args.length == 1 && args[0].equals("--info")) {
            return printInfo();
        }
        if (args.length == 1 && args[0].equals("--self-test")) {
            return selfTest();
        }
        if (args.length == 0) {
            throw new Failure(EXIT_USAGE, "nenhum argumento", true);
        }
        return run(parseArgs(args));
    }

    public static void main(String[] args) {
        int code;
        try {
            code = dispatch(args);
        } catch (Failure f) {
            System.err.println("erro: " + f.getMessage());
            if (f.showUsage) {
                usage();
            }
            code = f.code;
        } catch (OutOfMemoryError e) {
            System.err.println("erro: memória insuficiente");
            code = EXIT_IO;
        }
        System.out.flush();
        System.exit(code);
    }
}
