use ravel_ast::{Direction, StreamPort, Type};

pub(crate) type ReadyValidField = (&'static str, Direction, Type);

pub(crate) fn fields(direction: Direction, payload_ty: &Type) -> Vec<ReadyValidField> {
    match direction {
        Direction::Input => vec![
            ("valid", Direction::Input, Type::Bit),
            ("ready", Direction::Output, Type::Bit),
            ("data", Direction::Input, payload_ty.clone()),
        ],
        Direction::Output => vec![
            ("valid", Direction::Output, Type::Bit),
            ("ready", Direction::Input, Type::Bit),
            ("data", Direction::Output, payload_ty.clone()),
        ],
    }
}

pub(crate) fn module_owned_fields(stream: &StreamPort) -> Vec<String> {
    fields(stream.direction, &stream.payload_ty)
        .into_iter()
        .filter(|(_, direction, _)| matches!(direction, Direction::Output))
        .map(|(field, _, _)| format!("{}.{}", stream.name, field))
        .collect()
}

pub(crate) fn fire_stream(label: &str) -> Option<&str> {
    label
        .strip_suffix(".fire")
        .filter(|stream| !stream.is_empty())
}

pub(crate) fn is_fire_field(label: &str) -> bool {
    fire_stream(label).is_some()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn expands_input_stream_field_ownership() {
        let fields = fields(Direction::Input, &Type::UInt(32));

        assert_eq!(
            fields,
            vec![
                ("valid", Direction::Input, Type::Bit),
                ("ready", Direction::Output, Type::Bit),
                ("data", Direction::Input, Type::UInt(32)),
            ]
        );
    }

    #[test]
    fn lists_module_owned_output_stream_fields() {
        let stream = StreamPort {
            name: "out".to_string(),
            direction: Direction::Output,
            payload_ty: Type::UInt(8),
            payload_type_param_refs: Vec::new(),
            span: ravel_span::Span::line("test.rvl", 1),
        };

        assert_eq!(module_owned_fields(&stream), vec!["out.valid", "out.data"]);
    }

    #[test]
    fn recognizes_ready_valid_fire_labels() {
        assert_eq!(fire_stream("in.fire"), Some("in"));
        assert!(is_fire_field("out.fire"));
        assert_eq!(fire_stream(".fire"), None);
        assert!(!is_fire_field("fire"));
    }
}
