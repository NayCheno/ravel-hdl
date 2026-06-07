pub(crate) const SUPPORTED_READ_LATENCY: u32 = 1;
pub(crate) const MAX_SUPPORTED_PORTS: u32 = 2;

pub(crate) fn is_supported_read_latency(read_latency: u32) -> bool {
    read_latency == SUPPORTED_READ_LATENCY
}

pub(crate) fn is_supported_port_count(ports: u32) -> bool {
    (1..=MAX_SUPPORTED_PORTS).contains(&ports)
}
