//! bubble_bench (Rust 2021, somente biblioteca padrão) — extensão OPCIONAL e
//! EXPERIMENTAL do contrato lob-bench/1; não faz parte do escopo inicial
//! (C, C++, Java e Python) até decisão do orientador.
//!
//! Uso (docs/CONTRATO.md):
//!   bubble_bench --kernel classic|fixed --input ARQ [--warmup W] [--repetitions R] [--output ARQ]
//!   bubble_bench --info | --self-test
//!
//! Compilação sem cargo (nenhum download necessário):
//!   rustc --edition 2021 -C opt-level=3 -o build/rust-O3/bubble_bench src/rust/bubble_bench.rs
//!
//! Diferenças de linguagem a declarar: cada a[j] tem verificação de limites
//! (o compilador pode eliminá-la); sem opt-level, estouro aritmético gera pânico,
//! com opt-level=3 ele "dá a volta" (no domínio do contrato não há estouro).

use std::env;
use std::fmt::Write as _;
use std::fs;
use std::hint::black_box;
use std::io::{self, Write};
use std::process;
use std::time::Instant;

const CONTRACT: &str = "lob-bench/1";
const MIN_VALUE: i32 = -1_000_000;
const MAX_VALUE: i32 = 1_000_000;
const MAX_N: i32 = 1_000_000;
const EXIT_INVALID_RESULT: i32 = 1;
const EXIT_USAGE: i32 = 2;
const EXIT_IO: i32 = 3;
const MAX_REPEAT: u32 = 1000;

// ------------------------------------------------------------------- núcleos

/// Troca condicional: escreve somente quando a[j] > a[j+1].
#[inline(never)]
fn bubble_classic(a: &mut [i32]) {
    let n = a.len();
    for i in 0..n.saturating_sub(1) {
        // passes i = 0 .. N-2
        for j in 0..(n - i - 1) {
            // pares j = 0 .. N-i-2
            let x = a[j];
            let y = a[j + 1];
            if x > y {
                a[j] = y;
                a[j + 1] = x;
            }
        }
    }
}

/// Comparação-troca aritmética: duas escritas por par, sem desvio de troca no fonte.
#[inline(never)]
fn bubble_fixed(a: &mut [i32]) {
    let n = a.len();
    for i in 0..n.saturating_sub(1) {
        for j in 0..(n - i - 1) {
            let x = a[j];
            let y = a[j + 1];
            let b = (x > y) as i32; // conversão explícita de bool para 0/1
            let d = (y - x) * b; // no domínio, |y - x| <= 2e6
            a[j] = x + d;
            a[j + 1] = y - d;
        }
    }
}

// ------------------------------------------------------------ erros e saída

struct Failure {
    code: i32,
    message: String,
    show_usage: bool,
}

fn fail(code: i32, message: impl Into<String>) -> Failure {
    Failure { code, message: message.into(), show_usage: false }
}

fn usage_error(message: impl Into<String>) -> Failure {
    Failure { code: EXIT_USAGE, message: message.into(), show_usage: true }
}

fn emit(line: &str) {
    let stdout = io::stdout();
    let mut out = stdout.lock();
    // Erros de escrita (ex.: pipe fechado) encerram o programa silenciosamente.
    if writeln!(out, "{line}").and_then(|_| out.flush()).is_err() {
        process::exit(EXIT_IO);
    }
}

// ----------------------------------------------------------- leitura estrita

fn is_space(c: u8) -> bool {
    matches!(c, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c)
}

enum Token {
    Ok(i32),
    Eof,
    Bad,
    Range,
}

struct Tokenizer<'a> {
    data: &'a [u8],
    pos: usize,
}

impl Tokenizer<'_> {
    fn next_byte(&mut self) -> Option<u8> {
        let c = self.data.get(self.pos).copied();
        self.pos += 1;
        c
    }

    fn read(&mut self, allow_negative: bool, limit: i32) -> Token {
        let mut c = self.next_byte();
        while matches!(c, Some(ch) if is_space(ch)) {
            c = self.next_byte();
        }
        let mut ch = match c {
            None => return Token::Eof,
            Some(ch) => ch,
        };
        let mut negative = false;
        if ch == b'-' && allow_negative {
            negative = true;
            match self.next_byte() {
                Some(next) => ch = next,
                None => return Token::Bad,
            }
        }
        if !ch.is_ascii_digit() {
            return Token::Bad;
        }
        let mut v: i64 = 0;
        let mut too_big = false;
        let mut current = Some(ch);
        while let Some(d) = current {
            if is_space(d) {
                break;
            }
            if !d.is_ascii_digit() {
                return Token::Bad;
            }
            if !too_big {
                v = v * 10 + i64::from(d - b'0');
                too_big = v > i64::from(limit);
            }
            current = self.next_byte();
        }
        if too_big {
            return Token::Range;
        }
        Token::Ok((if negative { -v } else { v }) as i32)
    }
}

fn load_input(path: &str) -> Result<Vec<i32>, Failure> {
    let data = fs::read(path).map_err(|e| fail(EXIT_IO, format!("não foi possível abrir {path}: {e}")))?;
    let mut tokens = Tokenizer { data: &data, pos: 0 };
    let n = match tokens.read(false, MAX_N) {
        Token::Ok(n) => n as usize,
        Token::Eof => return Err(fail(EXIT_USAGE, "arquivo vazio: N ausente")),
        Token::Bad => return Err(fail(EXIT_USAGE, "N inválido")),
        Token::Range => return Err(fail(EXIT_USAGE, format!("N fora do intervalo [0, {MAX_N}]"))),
    };
    let mut values = Vec::with_capacity(n);
    for k in 0..n {
        match tokens.read(true, MAX_VALUE) {
            Token::Ok(v) => values.push(v),
            Token::Eof => return Err(fail(EXIT_USAGE, format!("esperados {n} valores, encontrados {k}"))),
            Token::Bad => return Err(fail(EXIT_USAGE, format!("valor inválido na posição {}", k + 1))),
            Token::Range => {
                return Err(fail(
                    EXIT_USAGE,
                    format!("valor fora do intervalo [{MIN_VALUE}, {MAX_VALUE}] na posição {}", k + 1),
                ))
            }
        }
    }
    if !matches!(tokens.read(true, MAX_VALUE), Token::Eof) {
        return Err(fail(EXIT_USAGE, format!("valores excedentes: esperados {n}")));
    }
    Ok(values)
}

fn write_output(path: &str, a: &[i32]) -> Result<(), Failure> {
    let mut text = String::with_capacity(a.len() * 9 + 16);
    let _ = writeln!(text, "{}", a.len()); // escrever em String nunca falha
    for v in a {
        let _ = writeln!(text, "{v}");
    }
    fs::write(path, text).map_err(|e| fail(EXIT_IO, format!("falha ao gravar {path}: {e}")))
}

// ---------------------------------------------------------------- argumentos

struct Options {
    kernel: String,
    input: String,
    output: Option<String>,
    warmup: u32,
    repetitions: u32,
}

fn parse_count(text: &str, min: u32, max: u32) -> Option<u32> {
    // Inteiro ASCII em [min, max]; zeros à esquerda são aceitos, como nas outras linguagens.
    if text.is_empty() || !text.bytes().all(|c| c.is_ascii_digit()) {
        return None;
    }
    let digits = text.trim_start_matches('0');
    if digits.len() > 9 {
        return None;
    }
    let v: u32 = if digits.is_empty() { 0 } else { digits.parse().ok()? };
    (min..=max).contains(&v).then_some(v)
}

fn parse_args(args: &[String]) -> Result<Options, Failure> {
    let (mut kernel, mut input, mut output) = (None, None, None);
    let (mut warmup, mut repetitions) = (None, None);
    let mut i = 0;
    while i < args.len() {
        let name = args[i].as_str();
        let value = args.get(i + 1).ok_or_else(|| usage_error(format!("falta o valor de {name}")))?;
        match name {
            "--kernel" if kernel.is_none() => {
                if value != "classic" && value != "fixed" {
                    return Err(usage_error("--kernel deve ser classic ou fixed"));
                }
                kernel = Some(value.clone());
            }
            "--input" if input.is_none() => input = Some(value.clone()),
            "--output" if output.is_none() => output = Some(value.clone()),
            "--warmup" if warmup.is_none() => {
                warmup = Some(parse_count(value, 0, MAX_REPEAT).ok_or_else(|| {
                    usage_error(format!("--warmup deve ser inteiro em [0, {MAX_REPEAT}]"))
                })?)
            }
            "--repetitions" if repetitions.is_none() => {
                repetitions = Some(parse_count(value, 1, MAX_REPEAT).ok_or_else(|| {
                    usage_error(format!("--repetitions deve ser inteiro em [1, {MAX_REPEAT}]"))
                })?)
            }
            _ => return Err(usage_error(format!("opção desconhecida ou repetida: {name}"))),
        }
        i += 2;
    }
    match (kernel, input) {
        (Some(kernel), Some(input)) => Ok(Options {
            kernel,
            input,
            output,
            warmup: warmup.unwrap_or(0),
            repetitions: repetitions.unwrap_or(1),
        }),
        _ => Err(usage_error("--kernel e --input são obrigatórios")),
    }
}

// ------------------------------------------------------------------ execução

fn elapsed_ns(start: Instant, end: Instant) -> u128 {
    end.duration_since(start).as_nanos()
}

fn run(opt: &Options) -> Result<i32, Failure> {
    let original = load_input(&opt.input)?;
    let n = original.len();
    let mut oracle = original.clone();
    oracle.sort_unstable(); // oráculo: fora da medição
    let kernel: fn(&mut [i32]) = if opt.kernel == "fixed" { bubble_fixed } else { bubble_classic };
    let total = opt.warmup + opt.repetitions;
    let mut any_invalid = false;

    emit("phase,repetition,alloc_ns,init_ns,sort_ns,validate_ns,free_ns,status");
    for r in 0..total {
        let warm = r < opt.warmup;
        let rep = if warm { r + 1 } else { r - opt.warmup + 1 };

        let a0 = Instant::now(); // 1. alocação (sem inicializar, como malloc)
        let mut work: Vec<i32> = Vec::with_capacity(n);
        let a1 = Instant::now();

        let i0 = Instant::now(); // 2. inicialização: cópia nova da mesma entrada
        work.extend_from_slice(&original);
        let i1 = Instant::now();
        black_box(work.as_mut_ptr());

        let s0 = Instant::now(); // 3. ordenação: única região do protocolo
        kernel(&mut work);
        let s1 = Instant::now();
        black_box(work.as_mut_ptr());

        let v0 = Instant::now(); // 4. validação do vetor inteiro
        let valid = work == oracle;
        let v1 = Instant::now();
        any_invalid |= !valid;

        if !warm && rep == opt.repetitions {
            if let Some(path) = &opt.output {
                write_output(path, &work)?; // fora de todas as fases
            }
        }

        let f0 = Instant::now(); // 5. liberação
        drop(work);
        let f1 = Instant::now();

        emit(&format!(
            "{},{},{},{},{},{},{},{}",
            if warm { "warmup" } else { "measure" },
            rep,
            elapsed_ns(a0, a1),
            elapsed_ns(i0, i1),
            elapsed_ns(s0, s1),
            elapsed_ns(v0, v1),
            elapsed_ns(f0, f1),
            if valid { "ok" } else { "invalid" }
        ));
    }
    Ok(if any_invalid { EXIT_INVALID_RESULT } else { 0 })
}

// ----------------------------------------------------------------- self-test

fn enumerate(alphabet: &[i32], lengths: std::ops::RangeInclusive<usize>, count: &mut u64) -> bool {
    let k = alphabet.len();
    for len in lengths {
        let mut digit = vec![0usize; len];
        loop {
            let v: Vec<i32> = digit.iter().map(|&d| alphabet[d]).collect();
            let mut expected = v.clone();
            expected.sort_unstable();
            let mut a = v.clone();
            let mut b = v;
            bubble_classic(&mut a);
            bubble_fixed(&mut b);
            if a != expected || b != expected {
                eprintln!("erro: self-test falhou para um vetor de tamanho {len}");
                return false;
            }
            *count += 1;
            let mut p = 0; // incrementa o "odômetro" na base k
            while p < len {
                digit[p] += 1;
                if digit[p] < k {
                    break;
                }
                digit[p] = 0;
                p += 1;
            }
            if p == len {
                break;
            }
        }
    }
    true
}

fn self_test() -> i32 {
    let mut count = 0u64;
    let ok = enumerate(&[-1, 0, 1], 0..=7, &mut count)
        && enumerate(&[MIN_VALUE, -1, 0, 1, MAX_VALUE], 0..=5, &mut count)
        && enumerate(&[0, 1], 8..=12, &mut count);
    if !ok {
        return EXIT_INVALID_RESULT;
    }
    emit(&format!("self-test ok: {count} vetores por kernel"));
    0
}

// ---------------------------------------------------------------------- info

fn json_string(s: &str) -> String {
    let mut out = String::from("\"");
    for ch in s.chars() {
        match ch {
            '"' | '\\' => {
                out.push('\\');
                out.push(ch);
            }
            c if (c as u32) < 0x20 => {
                let _ = write!(out, "\\u{:04x}", c as u32);
            }
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

fn print_info() -> i32 {
    // LOB_RUSTC_VERSION é definida pelo script de build (bench/profiles.py), se houver.
    let rustc = option_env!("LOB_RUSTC_VERSION").unwrap_or("desconhecida");
    emit(&format!(
        "{{\"contract\":\"{CONTRACT}\",\"language\":\"Rust\",\"value_type\":\"i32\",\"index_type\":\"usize\",\
         \"timer\":\"std::time::Instant\",\"timer_resolution_ns\":null,\"compiler_version\":{},\
         \"debug_assertions\":{},\"optimized\":{}}}",
        json_string(rustc),
        cfg!(debug_assertions),
        !cfg!(debug_assertions)
    ));
    0
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    let result = match args.as_slice() {
        [flag] if flag == "--info" => Ok(print_info()),
        [flag] if flag == "--self-test" => Ok(self_test()),
        [] => Err(usage_error("nenhum argumento")),
        _ => parse_args(&args).and_then(|opt| run(&opt)),
    };
    let code = match result {
        Ok(code) => code,
        Err(failure) => {
            eprintln!("erro: {}", failure.message);
            if failure.show_usage {
                eprintln!(
                    "uso: bubble_bench --kernel classic|fixed --input ARQ [--warmup W] [--repetitions R] [--output ARQ]\n     bubble_bench --info | --self-test"
                );
            }
            failure.code
        }
    };
    process::exit(code);
}
