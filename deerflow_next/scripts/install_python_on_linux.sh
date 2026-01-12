#!/bin/bash

# Stop on error
set -e

PYTHON_VERSION="3.12.12"
TAR_FILE="Python-${PYTHON_VERSION}.tgz"

echo "=== 开始安装 Python ${PYTHON_VERSION} ==="

# 1. Check if source file exists
if [ ! -f "$TAR_FILE" ]; then
    echo "错误: 未找到 $TAR_FILE"
    echo "请将下载好的 $TAR_FILE 上传到当前目录。"
    exit 1
fi

# 2. Install Build Dependencies
echo ">>> 正在检测系统包管理器并安装编译依赖..."
if command -v apt-get >/dev/null; then
    # Debian/Ubuntu
    sudo apt-get update
    sudo apt-get install -y build-essential zlib1g-dev libncurses5-dev libgdbm-dev libnss3-dev libssl-dev libreadline-dev libffi-dev libsqlite3-dev wget libbz2-dev
elif command -v yum >/dev/null; then
    # CentOS/RHEL
    sudo yum groupinstall -y "Development Tools"
    sudo yum install -y openssl-devel bzip2-devel libffi-devel zlib-devel readline-devel sqlite-devel
else
    echo "警告: 未识别的包管理器，请手动确保安装了 gcc, make, openssl-devel 等编译工具。"
fi

# 3. Extract
echo ">>> 解压源码包..."
tar -xf "$TAR_FILE"

# 4. Compile
CDIR="Python-${PYTHON_VERSION}"
if [ ! -d "$CDIR" ]; then
    echo "解压失败，目录 $CDIR 不存在"
    exit 1
fi

cd "$CDIR"
echo ">>> 配置编译选项 (Enable Optimizations)..."
./configure --enable-optimizations

echo ">>> 开始编译 (使用 $(nproc) 核心)..."
make -j $(nproc)

# 5. Install
echo ">>> 安装到系统 (altinstall)..."
sudo make altinstall

# 6. Verify
echo "=== 安装完成 ==="
echo "验证版本："
python3.12 --version

echo "您现在可以使用 'python3.12' 命令了。"
