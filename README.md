# minecraft-rs

A Minecraft Java Edition client built from scratch in Rust, hosting a fleet of bots organised as an
infantry platoon. A rewrite of [jayessdeesea/minecraft](https://github.com/jayessdeesea/minecraft).

Early days: the workspace's crates exist and say what each will hold; nothing runs yet.

## Building

```sh
cargo test --workspace
```

The toolchain is pinned by `rust-toolchain.toml`; `rustup` installs it on first use.

## Contributing

Changes start as issues - see [AGENTS.md](AGENTS.md), "How a change is made".

Licensed under the Apache License 2.0.
