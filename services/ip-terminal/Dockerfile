FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e

RUN apt-get update \
    && apt-get install -y --no-install-recommends iproute2 iputils-ping isc-dhcp-client dnsutils \
    && rm -rf /var/lib/apt/lists/*
COPY --chmod=755 start-schoollab-client /usr/local/bin/start-schoollab-client
RUN /bin/sh -n /usr/local/bin/start-schoollab-client
CMD ["/usr/local/bin/start-schoollab-client"]
