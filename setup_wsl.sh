#!/bin/bash
set -e

echo "Updating apt and installing basic tools..."
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y lsb-release wget gnupg ca-certificates curl build-essential git ccache glslang-tools libdrm-dev libgl1-mesa-dev libncurses-dev libtool nasm ninja-build pkg-config python3-venv qt6-base-dev qt6-tools-dev-tools qt6-wayland tar unzip zip autoconf autoconf-archive automake fonts-liberation2 libpulse-dev

echo "Installing Kitware CMake..."
wget -O - https://apt.kitware.com/keys/kitware-archive-latest.asc 2>/dev/null | gpg --dearmor - | tee /usr/share/keyrings/kitware-archive-keyring.gpg >/dev/null
echo "deb [signed-by=/usr/share/keyrings/kitware-archive-keyring.gpg] https://apt.kitware.com/ubuntu/ $(lsb_release -sc) main" | tee /etc/apt/sources.list.d/kitware.list
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y cmake

echo "Installing LLVM 21..."
wget -O /usr/share/keyrings/llvm-snapshot.gpg.key https://apt.llvm.org/llvm-snapshot.gpg.key
echo "deb [signed-by=/usr/share/keyrings/llvm-snapshot.gpg.key] https://apt.llvm.org/$(lsb_release -sc)/ llvm-toolchain-$(lsb_release -sc)-21 main" | tee -a /etc/apt/sources.list.d/llvm.list
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y clang-21 clangd-21 clang-tools-21 clang-format-21 clang-tidy-21 lld-21

echo "Installing Rust..."
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y

echo "Setup complete!"
