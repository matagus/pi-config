# Rust doc link map (verified URLs for artifact cross-links)

Every URL below was checked with `curl -o /dev/null -w "%{http_code}"` against
`doc.rust-lang.org/stable/`, and every `#fragment` was confirmed to exist as an
element id on its page. Use this file as the **only** source of external hrefs in
lesson artifacts: do not invent a doc URL from a guessed page name, and do not
"improve" an anchor by adding one that is not listed here.

Three families:

- `reference/` — the Rust Reference (language semantics).
- `book/` — The Rust Programming Language ("the book"), chapter sections.
- `std/` — Standard library API docs (rustdoc pages).

Also allowed, both stable: `error_codes/E####.html` (compiler diagnostics),
`nomicon/` (unsafe / UB deep dive), and pages under
`https://doc.rust-lang.org/cargo/reference/` for Cargo behaviour. Third-party crate APIs go to `https://docs.rs/<crate>/…` —
only when the crate's own surface matters, never for language concepts.

## How to use this map

1. While authoring, collect the Rust terms the lesson actually names
   (`match`, `Result`, `LazyLock`, `Deref`, …).
2. Look each up below. Link **the first mention in each section**, not every
   occurrence. 10–25 links per lesson reads well; 60 is noise and 3 is thin.
3. Terms missing here: link the closest parent page that *is* listed, or leave
   the term unlinked. Never ship a guessed href (see "Verifying a new URL").
4. Always write the full absolute URL. Never a relative path.

## Required link markup

The viewer opens each artifact in its own single-page window, so a plain
external link replaces the lesson and strands the reader. Every external link
must carry `target="_blank"`:

```html
<a href="https://doc.rust-lang.org/stable/book/ch06-02-match.html"
   target="_blank" rel="noreferrer noopener"><code>match</code></a><span
   class="ref" aria-hidden="true">↗</span>
```

`.ref` is the affordance the lesson stylesheet styles (arrow + hover colour);
`doclinks.py` emits exactly this shape, so hand-written links should match it.
Keep anchor text short — the keyword, type, or trait name, usually wrapped in
`<code>` because it is code.

Internal `#section` nav links stay plain: no `target`, no `.ref` span.

## Machine-readable aliases

Lines beginning `ALIAS:` are parsed by `scripts/doclinks.py inject`, which
auto-wraps first prose mentions of these terms in the markup above. Format:

    ALIAS: <term> | <url>

One term per line, exact surface form as it should appear in prose (backticks
are not part of the term). `inject` links each term at most once per page and
skips anything already inside `<code>`, `<pre>`, or an existing `<a>`, so this
list stays small and high-signal — the hand-authored per-section links described
in `lesson-template.md` do the precise work.

ALIAS: Ownership | https://doc.rust-lang.org/stable/book/ch04-01-what-is-ownership.html
ALIAS: borrowing | https://doc.rust-lang.org/stable/book/ch04-02-references-and-borrowing.html
ALIAS: slice | https://doc.rust-lang.org/stable/book/ch04-03-slices.html
ALIAS: UTF-8 | https://doc.rust-lang.org/stable/book/ch08-02-strings.html
ALIAS: iterators | https://doc.rust-lang.org/stable/book/ch13-02-iterators.html
ALIAS: closures | https://doc.rust-lang.org/stable/book/ch13-01-closures.html
ALIAS: pattern matching | https://doc.rust-lang.org/stable/book/ch18-03-pattern-syntax.html
ALIAS: exhaustive | https://doc.rust-lang.org/stable/reference/patterns.html#r-patterns.constraints.exhaustiveness-or-pattern
ALIAS: refutable | https://doc.rust-lang.org/stable/reference/patterns.html#refutability
ALIAS: trait bounds | https://doc.rust-lang.org/stable/reference/trait-bounds.html
ALIAS: lifetime elision | https://doc.rust-lang.org/stable/reference/lifetime-elision.html
ALIAS: deref coercion | https://doc.rust-lang.org/stable/reference/type-coercions.html
ALIAS: dynamic dispatch | https://doc.rust-lang.org/stable/reference/types/trait-object.html
ALIAS: interior mutability | https://doc.rust-lang.org/stable/book/ch15-05-interior-mutability.html
ALIAS: reference counted | https://doc.rust-lang.org/stable/book/ch15-04-rc.html
ALIAS: move semantics | https://doc.rust-lang.org/stable/reference/expressions.html#moved-and-copied-types
ALIAS: exhaustiveness checking | https://doc.rust-lang.org/stable/reference/patterns.html#r-patterns.constraints.exhaustiveness-or-pattern
ALIAS: tagged union | https://doc.rust-lang.org/stable/book/ch06-01-defining-an-enum.html
ALIAS: procedural macro | https://doc.rust-lang.org/stable/reference/procedural-macros.html
ALIAS: declarative macro | https://doc.rust-lang.org/stable/reference/macros-by-example.html
ALIAS: cargo workspace | https://doc.rust-lang.org/stable/book/ch14-03-cargo-workspaces.html
ALIAS: release profile | https://doc.rust-lang.org/stable/book/ch14-01-release-profiles.html
ALIAS: shared-state concurrency | https://doc.rust-lang.org/stable/book/ch16-03-shared-state.html
ALIAS: message passing | https://doc.rust-lang.org/stable/book/ch16-02-message-passing.html
ALIAS: unsafe code | https://doc.rust-lang.org/stable/book/ch19-01-unsafe-rust.html
ALIAS: raw pointer | https://doc.rust-lang.org/stable/reference/types/pointer.html#raw-pointers-const-and-mut
ALIAS: monomorphization | https://doc.rust-lang.org/stable/book/ch13-04-performance.html#comparing-performance-loops-vs-iterators
ALIAS: edition | https://doc.rust-lang.org/stable/book/appendix-05-editions.html

## Tier 1 — beginner concepts

| Term | Primary link | Secondary |
|---|---|---|
| Ownership, move semantics | `https://doc.rust-lang.org/stable/book/ch04-01-what-is-ownership.html` | `https://doc.rust-lang.org/stable/reference/expressions.html#moved-and-copied-types` |
| References & borrowing, `&T` / `&mut T` | `https://doc.rust-lang.org/stable/book/ch04-02-references-and-borrowing.html` | `https://doc.rust-lang.org/stable/reference/expressions.html#implicit-borrows` |
| Slices, `&[T]`, `&str` | `https://doc.rust-lang.org/stable/book/ch04-03-slices.html` | `https://doc.rust-lang.org/stable/reference/types/slice.html` |
| `String` vs `&str`, UTF-8 | `https://doc.rust-lang.org/stable/book/ch08-02-strings.html` | `https://doc.rust-lang.org/stable/std/string/struct.String.html` |
| `String::from_utf8_lossy` | `https://doc.rust-lang.org/stable/std/string/struct.String.html#method.from_utf8_lossy` | `https://doc.rust-lang.org/stable/std/string/struct.String.html#utf-8` |
| `Vec<T>`, capacity growth | `https://doc.rust-lang.org/stable/book/ch08-01-vectors.html` | `https://doc.rust-lang.org/stable/std/vec/struct.Vec.html` |
| Structs, fields, methods | `https://doc.rust-lang.org/stable/book/ch05-01-defining-structs.html` | `https://doc.rust-lang.org/stable/reference/items/structs.html` |
| Method syntax, auto-ref/deref | `https://doc.rust-lang.org/stable/book/ch05-03-method-syntax.html` | `https://doc.rust-lang.org/stable/reference/expressions/method-call-expr.html` |
| Enums as tagged unions | `https://doc.rust-lang.org/stable/book/ch06-01-defining-an-enum.html` | `https://doc.rust-lang.org/stable/reference/items/enumerations.html` |
| `match` and exhaustiveness | `https://doc.rust-lang.org/stable/book/ch06-02-match.html` | `https://doc.rust-lang.org/stable/reference/expressions/match-expr.html` |
| Exhaustiveness checking rule | `https://doc.rust-lang.org/stable/reference/patterns.html#r-patterns.constraints.exhaustiveness-or-pattern` | `https://doc.rust-lang.org/stable/error_codes/E0004.html` |
| Wildcard pattern `_` | `https://doc.rust-lang.org/stable/reference/patterns.html#wildcard-pattern` | `https://doc.rust-lang.org/stable/book/ch18-03-pattern-syntax.html` |
| Refutable vs irrefutable patterns | `https://doc.rust-lang.org/stable/reference/patterns.html#refutability` | `https://doc.rust-lang.org/stable/book/ch18-02-refutability.html` |
| `if let` and `let else` | `https://doc.rust-lang.org/stable/book/ch06-03-if-let.html` | `https://doc.rust-lang.org/stable/book/ch18-01-all-the-places-for-patterns.html` |
| Pattern syntax overview | `https://doc.rust-lang.org/stable/book/ch18-03-pattern-syntax.html` | `https://doc.rust-lang.org/stable/reference/patterns.html` |
| Option enum | `https://doc.rust-lang.org/stable/std/option/enum.Option.html` | `https://doc.rust-lang.org/stable/book/ch06-01-defining-an-enum.html#the-option-enum` |
| Result type | `https://doc.rust-lang.org/stable/std/result/enum.Result.html` | `https://doc.rust-lang.org/stable/book/ch09-02-recoverable-errors-with-result.html` |
| Panic and `unwrap` | `https://doc.rust-lang.org/stable/book/ch09-01-unrecoverable-errors-with-panic.html` | `https://doc.rust-lang.org/stable/book/ch09-03-to-panic-or-not-to-panic.html` |
| Question-mark error propagation | `https://doc.rust-lang.org/stable/book/ch09-02-recoverable-errors-with-result.html#a-shortcut-for-propagating-errors-the--operator` | `https://doc.rust-lang.org/stable/reference/expressions/operator-expr.html#r-expr.try` |
| Fallible `main`, Termination | `https://doc.rust-lang.org/stable/std/process/trait.Termination.html` | `https://doc.rust-lang.org/stable/book/ch09-03-to-panic-or-not-to-panic.html` |
| Iterators and adapters | `https://doc.rust-lang.org/stable/book/ch13-02-iterators.html` | `https://doc.rust-lang.org/stable/std/iter/index.html` |
| Closures and capture semantics | `https://doc.rust-lang.org/stable/book/ch13-01-closures.html` | `https://doc.rust-lang.org/stable/reference/types/closure.html` |
| Loop control flow | `https://doc.rust-lang.org/stable/book/ch03-05-control-flow.html` | `https://doc.rust-lang.org/stable/reference/expressions/loop-expr.html` |
| Modules, privacy, `pub(crate)` | `https://doc.rust-lang.org/stable/book/ch07-02-defining-modules-to-control-scope-and-privacy.html` | `https://doc.rust-lang.org/stable/reference/items/modules.html` |
| Packages and crates | `https://doc.rust-lang.org/stable/book/ch07-01-packages-and-crates.html` | `https://doc.rust-lang.org/stable/reference/names/namespaces.html` |
| Impl blocks | `https://doc.rust-lang.org/stable/reference/items/implementations.html` | `https://doc.rust-lang.org/stable/book/ch05-03-method-syntax.html` |
| Keyword list | `https://doc.rust-lang.org/stable/reference/keywords.html` | `https://doc.rust-lang.org/stable/book/appendix-01-keywords.html` |
| Expression precedence | `https://doc.rust-lang.org/stable/reference/expressions.html#expression-precedence` | — |

## Tier 2 — intermediate concepts

| Term | Primary link | Secondary |
|---|---|---|
| Generic data types | `https://doc.rust-lang.org/stable/book/ch10-01-syntax.html` | `https://doc.rust-lang.org/stable/reference/items/generics.html` |
| Traits and shared behaviour | `https://doc.rust-lang.org/stable/book/ch10-02-traits.html` | `https://doc.rust-lang.org/stable/reference/items/traits.html` |
| Trait bounds | `https://doc.rust-lang.org/stable/reference/trait-bounds.html` | — |
| Lifetime syntax | `https://doc.rust-lang.org/stable/book/ch10-03-lifetime-syntax.html` | — |
| Lifetime elision rules | `https://doc.rust-lang.org/stable/reference/lifetime-elision.html` | — |
| Trait objects and vtables | `https://doc.rust-lang.org/stable/reference/types/trait-object.html` | `https://doc.rust-lang.org/stable/book/ch17-02-trait-objects.html` |
| impl Trait argument and return position | `https://doc.rust-lang.org/stable/reference/types/impl-trait.html` | — |
| Type coercions, deref coercion | `https://doc.rust-lang.org/stable/reference/type-coercions.html` | — |
| Drop trait and cleanup order | `https://doc.rust-lang.org/stable/std/ops/trait.Drop.html` | `https://doc.rust-lang.org/stable/book/ch15-03-drop.html` |
| RAII guard types | `https://doc.rust-lang.org/stable/book/ch15-03-drop.html` | `https://doc.rust-lang.org/stable/std/ops/trait.Drop.html` |
| Box heap allocation | `https://doc.rust-lang.org/stable/book/ch15-01-box.html` | `https://doc.rust-lang.org/stable/std/boxed/struct.Box.html` |
| Rc reference counting | `https://doc.rust-lang.org/stable/book/ch15-04-rc.html` | `https://doc.rust-lang.org/stable/std/rc/struct.Rc.html` |
| Arc atomic reference counting | `https://doc.rust-lang.org/stable/std/sync/struct.Arc.html` | `https://doc.rust-lang.org/stable/book/ch16-03-shared-state.html` |
| Interior mutability and RefCell | `https://doc.rust-lang.org/stable/book/ch15-05-interior-mutability.html` | `https://doc.rust-lang.org/stable/std/cell/struct.RefCell.html` |
| Clone-on-write Cow | `https://doc.rust-lang.org/stable/std/borrow/enum.Cow.html` | — |
| Display and Debug formatting | `https://doc.rust-lang.org/stable/std/fmt/trait.Display.html` | `https://doc.rust-lang.org/stable/std/fmt/trait.Debug.html` |
| Format string grammar | `https://doc.rust-lang.org/stable/std/fmt/index.html` | — |
| Derivable traits | `https://doc.rust-lang.org/stable/book/appendix-03-derivable-traits.html` | `https://doc.rust-lang.org/stable/reference/attributes/derive.html` |
| must_use and lint attributes | `https://doc.rust-lang.org/stable/reference/attributes/diagnostics.html#the-must_use-attribute` | `https://doc.rust-lang.org/stable/reference/attributes/diagnostics.html` |
| derive attribute | `https://doc.rust-lang.org/stable/reference/attributes/derive.html` | — |
| Declarative macros with macro_rules | `https://doc.rust-lang.org/stable/reference/macros-by-example.html` | `https://doc.rust-lang.org/stable/book/ch19-06-macros.html` |
| Procedural macros | `https://doc.rust-lang.org/stable/reference/procedural-macros.html` | `https://doc.rust-lang.org/stable/book/ch19-06-macros.html` |
| Command output and child processes | `https://doc.rust-lang.org/stable/std/process/struct.Command.html#method.output` | `https://doc.rust-lang.org/stable/std/process/struct.Command.html` |
| Output struct (stdout/stderr buffers) | `https://doc.rust-lang.org/stable/std/process/struct.Output.html` | `https://doc.rust-lang.org/stable/std/process/struct.ExitStatus.html` |
| Exit codes and process exit | `https://doc.rust-lang.org/stable/std/process/struct.ExitCode.html` | `https://doc.rust-lang.org/stable/std/process/fn.exit.html` |
| Stdin handle and locking | `https://doc.rust-lang.org/stable/std/io/struct.Stdin.html` | — |
| Buffered reading with BufRead | `https://doc.rust-lang.org/stable/std/io/trait.BufRead.html` | — |
| File reading in the CLI project | `https://doc.rust-lang.org/stable/book/ch12-02-reading-a-file.html` | `https://doc.rust-lang.org/stable/std/fs/struct.File.html` |
| Writing automated tests | `https://doc.rust-lang.org/stable/book/ch11-01-writing-tests.html` | `https://doc.rust-lang.org/stable/book/ch11-03-test-organization.html` |
| Cargo workspaces | `https://doc.rust-lang.org/stable/book/ch14-03-cargo-workspaces.html` | — |
| Release profiles | `https://doc.rust-lang.org/stable/book/ch14-01-release-profiles.html` | — |
| Edition differences | `https://doc.rust-lang.org/stable/book/appendix-05-editions.html` | — |
| Serde derive round-trip | `https://docs.rs/serde/latest/serde/` | — |
| Clap derive subcommands | `https://docs.rs/clap/latest/clap/_derive/index.html` | — |
| rusqlite Connection | `https://docs.rs/rusqlite/latest/rusqlite/struct.Connection.html` | `https://docs.rs/rusqlite/latest/rusqlite/macro.params.html` |
| Regex crate compile | `https://docs.rs/regex/latest/regex/struct.Regex.html` | — |
| LazyLock static initialiser | `https://doc.rust-lang.org/stable/std/sync/lazy_lock/struct.LazyLock.html` | — |
| Cargo links manifest key conflicts | `https://doc.rust-lang.org/cargo/reference/build-scripts.html#the-links-manifest-key` | — |

## Tier 3 — advanced concepts

| Term | Primary link | Secondary |
|---|---|---|
| Unsafe blocks | `https://doc.rust-lang.org/stable/reference/unsafe-blocks.html` | `https://doc.rust-lang.org/stable/book/ch19-01-unsafe-rust.html` |
| Unsafe functions | `https://doc.rust-lang.org/stable/reference/unsafe-functions.html` | `https://doc.rust-lang.org/stable/book/ch19-01-unsafe-rust.html` |
| Raw pointers const and mut | `https://doc.rust-lang.org/stable/reference/types/pointer.html#raw-pointers-const-and-mut` | `https://doc.rust-lang.org/stable/std/primitive.pointer.html` |
| Nomicon overview | `https://doc.rust-lang.org/stable/nomicon/` | `https://doc.rust-lang.org/stable/nomicon/what-unsafe-does.html` |
| Send marker trait | `https://doc.rust-lang.org/stable/std/marker/trait.Send.html` | `https://doc.rust-lang.org/stable/book/ch16-04-extensible-concurrency-sync-and-send.html` |
| Sync marker trait | `https://doc.rust-lang.org/stable/std/marker/trait.Sync.html` | `https://doc.rust-lang.org/stable/book/ch16-04-extensible-concurrency-sync-and-send.html` |
| Mutex and lock guards | `https://doc.rust-lang.org/stable/std/sync/struct.Mutex.html` | `https://doc.rust-lang.org/stable/book/ch16-03-shared-state.html` |
| Thread spawn and static bound | `https://doc.rust-lang.org/stable/std/thread/fn.spawn.html` | `https://doc.rust-lang.org/stable/book/ch16-01-threads.html` |
| Channels and message passing | `https://doc.rust-lang.org/stable/std/sync/mpsc/index.html` | `https://doc.rust-lang.org/stable/book/ch16-02-message-passing.html` |
| Advanced traits | `https://doc.rust-lang.org/stable/book/ch19-03-advanced-traits.html` | `https://doc.rust-lang.org/stable/reference/items/traits.html` |
| Advanced types and newtypes | `https://doc.rust-lang.org/stable/book/ch19-04-advanced-types.html` | — |
| Inline attribute and monomorphization | `https://doc.rust-lang.org/stable/reference/attributes/codegen.html#the-inline-attribute` | `https://doc.rust-lang.org/stable/book/ch13-04-performance.html#comparing-performance-loops-vs-iterators` |
| Async await and futures | `https://doc.rust-lang.org/stable/book/ch17-00-async-await.html` | `https://doc.rust-lang.org/stable/reference/expressions/await-expr.html` |
| Linkage and FFI boundary | `https://doc.rust-lang.org/stable/reference/linkage.html` | — |
| anyhow context API | `https://docs.rs/anyhow/latest/anyhow/` | — |
| thiserror typed errors | `https://docs.rs/thiserror/latest/thiserror/` | — |
| Compiler error E0004 | `https://doc.rust-lang.org/stable/error_codes/E0004.html` | any `E####` under `error_codes/` |

## Verifying a new URL

Never ship a guessed href. Check the page:

```bash
curl -s -o /dev/null -w '%{http_code}\n' \
  https://doc.rust-lang.org/stable/reference/patterns.html
```

Then confirm the fragment really is an element id — rustdoc silently ignores
unknown fragments, so a 200 says nothing about the anchor:

```bash
curl -sL https://doc.rust-lang.org/stable/reference/patterns.html |
  grep -c 'id="r-patterns.constraints.exhaustiveness-or-pattern"'
```

If the count is `0`, drop the fragment or find the true id:
`grep -o 'id="[^"]*xhaust[^"]*"'`.

Or run the whole thing over a finished lesson:

```bash
python3 scripts/doclinks.py check <bundle>/index.html
```

### Confirmed 404 traps

These look plausible and are **not** valid on `/stable/`:
`reference/syntax.html`, `reference/lifetimes.html`, `reference/closures.html`,
`reference/slices.html`, `reference/array-types.html`, `reference/ffi.html`,
`reference/raw-types.html`, `reference/item-grammar.html`,
`reference/behavior-considerations-for-unsafe-code.html`,
`reference/expressions/operator-qualifier.html`,
`reference/expressions/match-expression.html`, `reference/attributes/index.html`,
`reference/attributes/syntax.html`, `reference/nomicon/`,
`book/ch07-02-modules.html`, `book/ch15-01-box-heap-allocation.html`,
`book/ch15-03-drop-trait.html`, `book/ch15-04-running-code-on-drop-with-the-drop-trait.html`,
`book/ch15-07-managing-rc-cycles-with-weak.html`,
`book/ch17-02-object-oriented-alternatives.html`,
`book/ch19-06-default-and-custom-derivations.html`, `std/lazy_static/`,
`std/lazy/struct.LazyLock.html`, `std/io/struct.BufRead.html`.
