use std::collections::HashMap;

use ravel_span::Span;

#[derive(Clone, Debug, Default)]
pub(crate) struct OwnerSet {
    spans: HashMap<String, Span>,
    order: Vec<String>,
}

impl OwnerSet {
    pub(crate) fn insert(&mut self, name: impl Into<String>, span: Span) -> Option<Span> {
        let name = name.into();
        if let Some(previous) = self.spans.get(&name) {
            return Some(previous.clone());
        }
        self.order.push(name.clone());
        self.spans.insert(name, span);
        None
    }

    pub(crate) fn insert_if_absent(&mut self, name: impl Into<String>, span: Span) {
        let name = name.into();
        if self.spans.contains_key(&name) {
            return;
        }
        self.order.push(name.clone());
        self.spans.insert(name, span);
    }

    pub(crate) fn iter(&self) -> impl Iterator<Item = (&str, &Span)> {
        self.order.iter().map(|name| {
            (
                name.as_str(),
                self.spans.get(name).expect("owner span exists"),
            )
        })
    }
}
