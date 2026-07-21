#!/bin/bash
set -e

echo "Installing LLVM 21..."
wget -qO- https://apt.llvm.org/llvm-snapshot.gpg.key | gpg --dearmor > /usr/share/keyrings/llvm-snapshot.gpg
echo "deb [signed-by=/usr/share/keyrings/llvm-snapshot.gpg] https://apt.llvm.org/$(lsb_release -sc)/ llvm-toolchain-$(lsb_release -sc)-21 main" | tee /etc/apt/sources.list.d/llvm.list
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y clang-21 clangd-21 clang-tools-21 clang-format-21 clang-tidy-21 lld-21

echo "Installing Rust..."
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y

echo "Setup complete!"
