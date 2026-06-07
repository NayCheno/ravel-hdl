use ravel_ast::Type;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum TypeFamily {
    SingleBit,
    Bool,
    Clock,
    Reset,
    UInt(u32),
    Int(u32),
}

pub(crate) fn type_family(ty: &Type) -> Option<TypeFamily> {
    match ty {
        Type::Bit | Type::UInt(1) => Some(TypeFamily::SingleBit),
        Type::Bool => Some(TypeFamily::Bool),
        Type::Clock => Some(TypeFamily::Clock),
        Type::Reset => Some(TypeFamily::Reset),
        Type::UInt(width) => Some(TypeFamily::UInt(*width)),
        Type::Int(width) => Some(TypeFamily::Int(*width)),
        Type::Custom(_) | Type::Raw(_) => None,
    }
}

pub(crate) fn type_family_width(family: TypeFamily) -> u32 {
    match family {
        TypeFamily::SingleBit | TypeFamily::Bool | TypeFamily::Clock | TypeFamily::Reset => 1,
        TypeFamily::UInt(width) | TypeFamily::Int(width) => width,
    }
}
