# Rust idiom catalog for repo-history lessons

Pick **one** idiom per lesson as the deep-dive ("Idiom of the lesson"). Use this
list to name it consistently across lessons so the artifact set reads like a
curriculum, not a pile of notes. Each entry: what to look for in the diff, and
the teaching hook.

## Doc links are part of the idiom choice

Every idiom named here has a verified home in the official docs. Take the href
from `rust-doc-links.md` — never from memory — and link it in the lesson's idiom
definition prose plus every construct the deep-dive names. The "Docs" column
below is the shortlist per idiom, written as paths relative to
`https://doc.rust-lang.org/stable/` (or `https://docs.rs/` for a `docs.rs/…`
entry). Expand them into full URLs when writing the href — an artifact needs the
absolute URL — and prefer the row in `rust-doc-links.md` when it has one, since
that file carries the verified anchors.

Anti-pattern critique links (`unwrap`, `clone`, per-call `Regex`, `&String`
params, `Result<(), String>`) belong in section 5, where the reader is being told
the code is wrong and can check that against the source of authority.

## Tier 1 — beginner (commits 1–40 of a young CLI crate)

| Idiom | Look for | Teaching hook | Docs |
|---|---|---|---|
| Ownership & borrow basics | `&String` vs `&str`, `fn f(v: Vec<T>)` taking by value then dropping | Why does the compiler care who owns the buffer? | `book/ch04-01`, `book/ch04-02`, `reference/expressions.html#moved-and-copied-types` |
| `String` vs `&str` | `.to_string()`, `.to_owned()`, `.as_str()`, `Cow<str>` | Copies vs views; when a clone is actually needed | `book/ch08-02`, `std/string/struct.String.html`, `std/borrow/enum.Cow.html` |
| `Result` / `Option` fundamentals | `.unwrap()`, `.expect(msg)`, `match x { Ok(v) => .. }` | Early code leans on unwrap; show what can panic and why | `std/result/enum.Result.html`, `std/option/enum.Option.html`, `book/ch09-01` |
| `?` operator & error propagation | Functions returning `Result<..>`, `Box<dyn Error>`, later `anyhow::Result` | The single biggest readability win in Rust | `book/ch09-02#a-shortcut-for-propagating-errors-the--operator`, `reference/expressions/operator-expr.html#r-expr.try` |
| Iterators vs index loops | `(0..n)` vs `.iter().filter().map().collect()` | Zero-cost abstraction, bounds-check elision | `book/ch13-02`, `book/ch13-04-performance`, `std/iter/index.html` |
| `for` over collections | `for line in output.lines()` | Laziness and no manual index bookkeeping | `reference/expressions/loop-expr.html`, `book/ch03-05` |
| Struct + `impl` block | Plain struct with fields, methods in `impl` | Data + behaviour without inheritance | `book/ch05-01`, `reference/items/structs.html`, `reference/items/implementations.html` |
| Enum as tagged union | `enum Mode { Minimal, Aggressive }` | Exhaustive `match`; adding a variant breaks the build | `book/ch06-01`, `reference/items/enumerations.html` |
| Pattern matching on enums | `match cmd { Commands::Ls{..} => .. }` | Compiler-enforced completeness | `book/ch06-02`, `reference/expressions/match-expr.html`, `error_codes/E0004.html` |
| Slice & `Vec<T>` growth | `Vec::new()`, `push`, `with_capacity` | Amortized doubling; capacity vs len | `book/ch08-01`, `book/ch04-03`, `reference/types/slice.html` |

## Tier 2 — intermediate (mid-life of a CLI crate)

| Idiom | Look for | Teaching hook | Docs |
|---|---|---|---|
| Clap derive dispatch | `#[derive(Parser)]`, `enum Commands`, `#[command(subcommand)]` | How a Rust CLI stays type-safe end to end | `docs.rs/clap/latest/clap/_derive/index.html`, `reference/procedural-macros.html` |
| Trait objects vs generics | `dyn Fn(&str) -> String` filters, `impl Trait` args | Static vs dynamic dispatch, vtable cost | `reference/types/trait-object.html`, `book/ch17-02-trait-objects`, `reference/types/impl-trait.html` |
| `LazyLock` / `once_cell` regex | `static RE: LazyLock<Regex> = LazyLock::new(..)` | Compile-once semantics; why `regex::Regex` inside a hot loop hurts | `std/sync/lazy_lock/struct.LazyLock.html`, `docs.rs/regex/latest/regex/struct.Regex.html` |
| Lifetimes in real code | `fn parse<'a>(s: &'a str) -> Vec<&'a str>` | Elision rules; where they stop working | `book/ch10-03-lifetime-syntax`, `reference/lifetime-elision.html` |
| `Cow<'_, str>` | ANSI-strip path returning borrowed or owned | Avoid allocating when nothing changed | `std/borrow/enum.Cow.html` |
| Iterator adaptor chains | `.lines().filter_map(..).take_while(..).collect::<Vec<_>>()` | Compose transforms without intermediate vectors | `book/ch13-02`, `std/iter/index.html` |
| `filter_map` vs `filter`+`map` | `.filter_map(|l| l.strip_prefix("## "))` | One pass, unwraps Option for free | `std/iter/trait.Iterator.html#method.filter_map` |
| `Display`/`Debug` derives | `#[derive(Debug)]`, `impl fmt::Display` | `{}` vs `{:?}`, user-facing vs developer-facing | `std/fmt/trait.Display.html`, `std/fmt/trait.Debug.html`, `reference/attributes/derive.html` |
| Crate dependency surgery | Cargo.toml diffs removing heavy deps | Feature flags, binary size, compile time | `book/ch14-01-release-profiles`, `book/appendix-05-editions` |
| Module system & visibility | `mod x;`, `pub(crate)`, `use` re-exports | Encapsulation without classes | `book/ch07-02-defining-modules-to-control-scope-and-privacy`, `reference/items/modules.html`, `reference/names/namespaces.html` |
| Exit codes & process control | `std::process::exit(code)`, `Command::output()` | Interop boundary: child status into parent semantics | `std/process/struct.ExitCode.html`, `std/process/fn.exit.html`, `std/process/struct.Command.html#method.output` |
| Stdin/stdout plumbing | `io::stdin().lock()`, `BufReader::lines()` | Buffered reading, lock contention | `std/io/struct.Stdin.html`, `std/io/trait.BufRead.html` |
| Serde round-trip | `#[derive(Serialize, Deserialize)]`, `serde_json::from_str` | Struct <-> JSON without reflection | `docs.rs/serde/latest/serde/` |
| Config file loading | TOML parse into struct, defaults via `unwrap_or` | Layered config, `Option` for "unset" | `std/option/enum.Option.html#method.unwrap_or` |
| SQLite via rusqlite | `Connection::open`, `params![]`, `Statement::query_map` | Fallible FFI-ish API design, `links = "sqlite3"` conflicts | `docs.rs/rusqlite/latest/rusqlite/struct.Connection.html`, `cargo/reference/build-scripts.html#the-links-manifest-key` |

## Tier 3 — advanced (later refactors)

| Idiom | Look for | Teaching hook | Docs |
|---|---|---|---|
| `Arc`/`Mutex` shared state | `LazyLock<Mutex<Option<Conn>>>` | Interior mutability across threads without `&mut` | `std/sync/struct.Arc.html`, `std/sync/struct.Mutex.html`, `book/ch16-03-shared-state` |
| `Send`/`Sync` bounds | Errors mentioning them; wrapper types | What makes a type safe to move/share | `std/marker/trait.Send.html`, `std/marker/trait.Sync.html`, `book/ch16-04-extensible-concurrency-sync-and-send` |
| RAII guard patterns | Guard structs whose `Drop` flushes/closes | Deterministic cleanup instead of finally-blocks | `std/ops/trait.Drop.html`, `book/ch15-03-drop` |
| Newtype pattern | `struct Sha(String)` wrapping a primitive | Type safety without allocation cost | `book/ch19-04-advanced-types` |
| Builder pattern | `Config::builder().x(..).build()` | Many optional params without telescoping constructors | `book/ch19-04-advanced-types` |
| Custom errors + `source()` | `#[derive(Error)]`, `impl std::error::Error` | Error chains that survive `?` | `std/error/index.html`, `docs.rs/thiserror/latest/thiserror/` |
| anyhow vs thiserror | Context strings vs typed enums | Library errors should be typed; app errors should be ergonomic | `docs.rs/anyhow/latest/anyhow/`, `docs.rs/thiserror/latest/thiserror/` |
| `#[must_use]` / lint attributes | Attributes on functions and crates | Making the compiler enforce intent | `reference/attributes/diagnostics.html#the-must_use-attribute` |
| Test module layout | `#[cfg(test)] mod tests`, snapshot-ish asserts | Unit tests living beside code | `book/ch11-01-writing-tests`, `book/ch11-03-test-organization` |
| Property-style / fixture tests | Reading fixtures from `tests/` | Testing parsers against recorded output | `book/ch11-03-test-organization` |
| Unsafe / FFI boundaries | `unsafe`, raw pointers, C interop | Where the safety contract must be written by hand | `reference/unsafe-blocks.html`, `reference/types/pointer.html#raw-pointers-const-and-mut`, `nomicon/`, `reference/linkage.html` |
| Async runtimes | tokio/axum appearing in a separate workspace | Why a <10ms-startup CLI refuses async deps | `book/ch17-00-async-await`, `reference/expressions/await-expr.html` |
| Monomorphization cost | Generic fn used at many call sites | Code bloat vs dynamic dispatch trade-off | `reference/attributes/codegen.html#the-inline-attribute`, `book/ch13-04-performance` |
| `Deref`, `Index`, operator overloads | `impl Deref for ..` | Power tools; easy to abuse | `reference/type-coercions.html`, `std/ops/trait.Deref.html` |
| Workspace & feature architecture | Separate Cargo workspaces, feature gates | Build-graph hygiene, license separation | `book/ch14-03-cargo-workspaces` |

## Anti-pattern prompts (use for critique sections)

Real early-stage code is a better teacher than polished code. For each lesson,
find at least one thing to critique and, if history provides it, the commit that
fixed it. Link both halves: the construct as the docs define it, and the correct
alternative the docs recommend.

- Bare `.unwrap()` on fallible I/O or parsing → later became `?` + context.
  `book/ch09-01-unrecoverable-errors-with-panic.html` + `book/ch09-02-recoverable-errors-with-result.html`
- `clone()` inserted to satisfy the borrow checker rather than reborrowing.
  `book/ch04-02-references-and-borrowing.html` + `std/clone/trait.Clone.html`
- Rebuilding a `Regex` per call instead of a `LazyLock` static.
  `std/sync/lazy_lock/struct.LazyLock.html` + `docs.rs/regex/latest/regex/struct.Regex.html`
- `String` concatenation in a loop instead of `write!`/`push_str`/`join`.
  `std/string/struct.String.html` + `std/fmt/index.html`
- Returning `Result<(), String>` instead of a proper error type.
  `std/error/index.html` + `docs.rs/thiserror/latest/thiserror/`
- Taking `&String` / `&Vec<T>` parameters instead of `&str` / `&[T]`.
  `reference/type-coercions.html` + `book/ch04-03-slices.html`
- `for i in 0..v.len()` indexing instead of iterators.
  `book/ch13-02-iterators.html` + `book/ch13-04-performance.html#comparing-performance-loops-vs-iterators`
- Whole-file read then split, where a streaming `BufRead` would do.
  `std/io/trait.BufRead.html` + `book/ch12-02-reading-a-file.html`
- Silent `let _ = ..` discarding an error.
  `reference/attributes/diagnostics.html#the-must_use-attribute`
- Public fields everywhere instead of accessors on invariants.
  `reference/names.html` + `book/ch05-02-example-structs.html`

## Quiz question shapes

Write questions that only make sense if the learner read the code. Mix types:

1. **Predict the compiler.** Show a snippet; ask whether it builds, and why.
2. **Spot the panic.** Given an `unwrap`, what input crashes it?
3. **Refactor target.** Which change removes the most ceremony here?
4. **Ownership reasoning.** Why does this need a clone / why doesn't it?
5. **History check.** What did this project replace, and what did it buy them?
6. **Trade-off.** Why is `bytes / 4` acceptable but not a real tokenizer?
7. **Fill the gap.** A `match` arm or trait bound is missing; which one?

Answer key goes in the same artifact under `<details>`, never hidden behind JS.
