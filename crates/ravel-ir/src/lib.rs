use ravel_ast::Module;
use serde::{Deserialize, Serialize};

/// Placeholder for a future canonical RavelHDL IR.
///
/// For v0.1, this wrapper keeps the architecture explicit without adding an
/// unnecessary second representation too early.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CoreModule {
    pub source: Module,
}

pub fn canonicalize(module: Module) -> CoreModule {
    CoreModule { source: module }
}
