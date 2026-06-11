FROM ubuntu:24.04@sha256:786a8b558f7be160c6c8c4a54f9a57274f3b4fb1491cf65146521ae77ff1dc54

ARG RAVEL_INSTALL_YOSYS=0
ARG APT_RETRIES=3
ENV DEBIAN_FRONTEND=noninteractive
ENV PATH="/root/.cargo/bin:/root/.local/bin:${PATH}"

RUN apt-get -o Acquire::Retries=${APT_RETRIES} update \
    && apt-get -o Acquire::Retries=${APT_RETRIES} install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        curl \
        git \
        iverilog \
        make \
        nodejs \
        pkg-config \
        python-is-python3 \
        python3 \
        python3-venv \
        verilator \
    && rm -rf /var/lib/apt/lists/*

RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs \
        | sh -s -- -y --profile minimal --default-toolchain stable \
    && rustup component add rustfmt clippy

RUN curl -LsSf https://astral.sh/uv/install.sh | sh

RUN if [ "${RAVEL_INSTALL_YOSYS}" = "1" ]; then \
        apt-get -o Acquire::Retries=${APT_RETRIES} update \
        && apt-get -o Acquire::Retries=${APT_RETRIES} install -y --no-install-recommends yosys \
        && rm -rf /var/lib/apt/lists/*; \
    fi

WORKDIR /workspace
