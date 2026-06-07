pub(crate) fn is_rhs_builtin(ident: &str) -> bool {
    matches!(ident, "zext" | "sext" | "trunc" | "true" | "false")
}
