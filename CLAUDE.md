# CLAUDE.md — Clean Code Practices

A language-agnostic coding standard. Drop this into any project.
When a rule conflicts with expedience, prefer the rule — then note the exception in code review.

---

## 1. Golden Rules (read first)

1. **Clarity over cleverness.** Optimize for the next reader, not for the writer. If a line needs decoding, rewrite it.
2. **One responsibility per unit.** A function does one thing; a file/module owns one concern.
3. **No magic values.** Every threshold, limit, path, and key is a named constant or config value.
4. **Make behavior reproducible.** Same input + same config ⇒ same output. Seed anything random.
5. **Fail loudly and early.** Validate inputs at the boundary; raise clear errors instead of returning silent garbage.
6. **Delete dead code.** No commented-out blocks, unused imports, or "just in case" functions. Git is the history.
7. **Code says *how*; comments and docs say *why*.**
8. **Leave it cleaner than you found it** — but keep refactors separate from behavior changes.

---

## 2. Naming

- **Say what it is, not how it's stored.** `active_users`, not `arr2`.
- Functions are **verbs**: `parse_config`, `fetch_user`, `is_valid`.
- Variables/collections are **nouns**; pluralize collections: `items`, `errors`, `ids`.
- Booleans read as predicates: `is_ready`, `has_access`, `should_retry`.
- Constants are `UPPER_SNAKE_CASE`. Follow the language's convention for everything else (`snake_case`/`camelCase`, `PascalCase` for types).
- **No cryptic abbreviations.** Domain-standard short names (`id`, `url`, `db`) are fine; `usr`, `cfg2`, `tmp3` are not.
- Include units when ambiguous: `timeout_seconds`, `max_size_bytes`, `width_px`.
- **No single-letter names** except conventional loop indices (`i`, `j`) or math (`x`, `y`).
- Avoid encoding type in the name (no Hungarian notation); let the type system do that.

---

## 3. Functions

- **Small.** Aim for ≤ ~30 lines. If it scrolls, split it.
- **One level of abstraction per function.** Don't mix high-level flow with low-level detail.
- **≤ 3–4 parameters.** More → pass a small struct/object/dataclass.
- **No boolean flag parameters** that switch behavior. Write two clearly named functions instead.
- **Return values; don't mutate arguments** — unless mutation is the explicit, documented purpose.
- **Pure where possible.** Push side effects (I/O, network, disk, globals) to the edges; keep the core logic pure and testable.
- **Guard clauses over nesting.** Return/raise early; keep the happy path un-indented.
- **No hidden side effects.** A function named `get_x` must not also write to disk.

---

## 4. Structure & Modularity

- **Separate concerns:** I/O, business logic, and presentation live in different modules.
- **Entry points stay thin** — they parse input and orchestrate; they contain no core logic.
- **Depend on abstractions, not details.** Pass dependencies in (inject) rather than reaching for globals/singletons.
- **DRY, but don't over-abstract.** Duplicate twice before extracting; a wrong abstraction costs more than duplication.
- **Don't create a layer until there are ≥2 things that need it.** Avoid speculative generality (YAGNI).
- **Keep modules cohesive:** everything in a file should be about the same thing.
- Prefer composition over deep inheritance hierarchies.

---

## 5. Constants & Configuration

- **No magic numbers or strings in logic.** Name them; add a one-line comment on *why* that value.
- **Centralize configuration** in one place (config file / object / env), never scattered across the codebase.
- Every tunable gets: a name, a default, a unit/range, and a rationale.
- **Never commit secrets.** Read credentials from environment/secret store; keep a `.env.example` with keys but no values.
- Document non-obvious defaults where they're defined.

---

## 6. Error Handling

- **Validate at the boundary:** check inputs, file existence, network responses, and preconditions before using them.
- Raise **specific, actionable errors** with context (`f"User not found: {id}"`), not bare asserts or silent `null`/`None`.
- **Never swallow errors.** No empty `catch {}` / bare `except:`. Catch the narrowest type you can name.
- If you intentionally skip/continue, **log what was skipped and why**.
- Clean up resources deterministically (context managers / `try…finally` / `defer` / RAII). Release files, sockets, locks even on error.
- Don't use exceptions for normal control flow.

---

## 7. Comments & Documentation

- Comment the **why**, never the **what**. `# retry: upstream is flaky under load` is useful; `# increment i` is noise.
- **Document every public function/class/module** (docstring/JSDoc/etc.): purpose, params, return, and non-obvious behavior.
- Keep a comment next to any empirically tuned or surprising value explaining the tradeoff.
- **No stale comments.** A wrong comment is worse than none — update or delete it with the code.
- No TODO/FIXME left in shipped code unless it's tracked and referenced.

---

## 8. Types & Data

- **Use the type system.** Type-hint/annotate public interfaces; prefer precise types over `any`/bare containers.
- **Make illegal states unrepresentable.** Use structs/enums/dataclasses instead of loose dicts and stringly-typed values.
- **Prefer immutability.** Default to `const`/`final`/`frozen`; mutate only when there's a reason.
- Validate and parse external data into typed structures at the edge; keep the interior trusted.

---

## 9. Logging

- Use a **logging library, not `print`**, in library/module code.
- Pick the right level: `DEBUG` (detail), `INFO` (milestones), `WARN` (recoverable), `ERROR` (failures).
- Log decisions that matter for debugging; don't log inside tight loops at `INFO`.
- **Never log secrets or PII.** Include enough context (ids, counts) to diagnose without a debugger.

---

## 10. Testing

- **Test the pure core** and the edge cases that break in production: empty input, boundary values, all-same, all-different, error paths.
- Tests are **deterministic, fast, and isolated** — no real network/clock/filesystem unless that's the point; fake or inject them.
- **Test behavior, not implementation.** Names describe the behavior: `test_rejects_expired_token`.
- Arrange–Act–Assert; one logical assertion per test.
- A bug fix starts with a failing test that reproduces it.

---

## 11. Reproducibility & Dependencies

- Same input + config ⇒ identical output. **Seed all randomness** and expose the seed.
- Don't rely on unordered iteration for anything that affects output.
- **Pin dependencies** to tested versions; keep the lockfile committed.
- Add a dependency only when it earns its weight; prefer the standard library first.
- Document setup in the README: exact commands to install and run.

---

## 12. Formatting & Tooling

- **Auto-format** (Black/Prettier/gofmt/rustfmt/…) — never hand-format or argue about style in review.
- **Lint** and treat warnings as errors; no unused imports/variables.
- Consistent indentation, UTF-8, newline at EOF, no trailing whitespace.
- One statement per line; break long expressions readably.
- Configure format/lint in the repo so everyone gets the same result.

---

## 13. Git & Commits

- **Small, focused commits** with imperative subjects: `Add retry to upload client`.
- One logical change per commit; don't mix refactor + feature + formatting.
- Don't commit: build artifacts, `.env`/secrets, dependencies (`node_modules`, `.venv`), large binaries, editor files. Maintain `.gitignore`.
- Write PR/commit bodies explaining **why**, not just what.
- Keep the working tree clean; no stray scratch files in the repo.

---

## 14. README (every project)

At minimum:
1. **What it does** — one paragraph.
2. **How to run** — setup + the exact command.
3. **Approach / key decisions** — and the tradeoffs behind them.
4. **Configuration** — the important knobs and their defaults.
5. **Limitations & assumptions** — be honest.

---

## 15. Definition of Done

Before calling any change complete:
- [ ] Does one thing; scope didn't creep.
- [ ] No magic values; config centralized and documented.
- [ ] Formatter + linter clean; public interfaces typed and documented.
- [ ] Meaningful tests pass, including edge and error cases.
- [ ] Errors validated at boundaries; resources released.
- [ ] Dead code, debug prints, and stray files removed.
- [ ] README/docs updated if behavior or setup changed.
- [ ] Re-running produces the same result.

---

*Keep it simple. A reviewer should understand the change in one read.*
