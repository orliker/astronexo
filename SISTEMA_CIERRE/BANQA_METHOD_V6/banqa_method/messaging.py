from __future__ import annotations

import hashlib

from .models import BanqaProfile, Evidence, MessageDraft

_SUPPORTED_LANGUAGES = {"es", "pt-pt", "en"}
_USABLE_CONFIDENCE = 0.6


def _variant(profile: BanqaProfile, options: tuple[str, ...], salt: str) -> str:
    digest = hashlib.sha256(f"{profile.lead_id}:{salt}".encode("utf-8")).digest()
    return options[digest[0] % len(options)]


def _normalize_language(language: str) -> str:
    normalized = language.strip().lower()
    if normalized not in _SUPPORTED_LANGUAGES:
        raise ValueError("language must be 'es', 'pt-pt' or 'en'")
    return normalized


def _usable_evidence(profile: BanqaProfile) -> tuple[Evidence, ...]:
    return tuple(item for item in profile.evidence if item.confidence >= _USABLE_CONFIDENCE)


def _ensure_generation_allowed(profile: BanqaProfile) -> tuple[Evidence, ...]:
    if not isinstance(profile, BanqaProfile):
        raise ValueError("profile must be a BanqaProfile instance")
    if profile.state != "ENVIAR_HOY":
        raise ValueError("messages can only be generated for ENVIAR_HOY profiles")
    usable = _usable_evidence(profile)
    if not usable:
        raise ValueError("messages require usable evidence")
    return usable


def _pick_email_evidence(usable: tuple[Evidence, ...]) -> Evidence:
    return usable[0]


def _distinct_safe_claim(candidate: Evidence, already: Evidence) -> bool:
    """A second evidence is only worth adding if it brings a different claim."""
    return candidate.safe_claim.strip().lower() != already.safe_claim.strip().lower()


def _pick_email_evidence_pair(usable: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
    """Return up to two usable evidences for a richer email body.

    The first is the primary observation; the second (if any usable one with a
    *distinct* safe_claim exists) is woven in as a reinforcing detail. Selection
    stays deterministic: it follows the existing ``usable`` ordering, so the same
    profile always yields the same pair.
    """
    primary = usable[0]
    for candidate in usable[1:]:
        if _distinct_safe_claim(candidate, primary):
            return (primary, candidate)
    return (primary,)


def _pick_whatsapp_evidence(usable: tuple[Evidence, ...]) -> Evidence:
    return usable[0]


def _pick_instagram_evidence(usable: tuple[Evidence, ...]) -> Evidence:
    for item in usable:
        kind = item.kind.lower()
        if "instagram" in kind or "premium" in kind:
            return item
    for item in usable:
        if item.kind.lower() in {"official_web", "official_network", "expansion"}:
            return item
    return usable[0]


def _email_subject(company_name: str, language: str) -> str:
    short_name = " ".join(company_name.split()[:2])
    if language == "pt-pt":
        return f"Uma ideia para {short_name}"
    if language == "en":
        return f"An idea for {short_name}"
    return f"Una idea para {short_name}"


def _email_preview(company_name: str, language: str) -> str:
    if language == "pt-pt":
        return f"Vi uma oportunidade clara entre a presença visual da {company_name} e a conversão do site."
    if language == "en":
        return f"I saw a clear opportunity between {company_name}'s visual presence and how the site converts."
    return f"Vi una oportunidad clara entre la fuerza visual de {company_name} y la conversión de la web."


def _email_second_detail(secondary: Evidence, language: str) -> str:
    """A short bridging sentence that weaves a second, distinct evidence in.

    Uses ONLY ``secondary.safe_claim`` (no invented data) so the email stays
    evidence-grounded while reading more naturally with two observations.
    """
    if language == "pt-pt":
        return f"Reparei ainda noutro detalhe: {secondary.safe_claim} "
    if language == "en":
        return f"I also noticed another detail: {secondary.safe_claim} "
    return f"Y me fijé también en otro detalle: {secondary.safe_claim} "


def generate_email(profile: BanqaProfile, language: str = "es") -> MessageDraft:
    language = _normalize_language(language)
    usable = _ensure_generation_allowed(profile)
    pair = _pick_email_evidence_pair(usable)
    evidence = pair[0]
    secondary = pair[1] if len(pair) > 1 else None
    second_detail = _email_second_detail(secondary, language) if secondary is not None else ""

    if language == "pt-pt":
        offer = (
            f"posso mostrar uma pré-visualização breve pensada para a {profile.company_name}"
            if profile.preview_recommended
            else f"posso partilhar uma direção inicial pensada para a {profile.company_name}"
        )
        opportunity = _variant(
            profile,
            (
                "a experiência digital podia ordenar melhor todas essas áreas e conduzir cada visita ao contacto certo",
                "o site podia explicar essa amplitude mais depressa e criar um caminho mais claro para pedidos reais",
                "há uma oportunidade para ligar melhor serviços, projetos e próximo passo numa só experiência",
            ),
            "email-opportunity-pt",
        )
        body = (
            f"Olá, estive a ver a {profile.company_name} e houve um detalhe muito concreto: "
            f"{evidence.safe_claim} {second_detail}"
            f"Com essa base, acredito que {opportunity}. "
            "Sou o Alex, da AstroNexo Studio, e trabalho experiências digitais para negócios "
            "que precisam de apresentar melhor o seu valor e transformar visitas em consultas. "
            f"Se fizer sentido, {offer}; "
            "e, se não for o momento, sem problema."
        )
    elif language == "en":
        offer = (
            f"I can show you a short preview of how I would approach it for {profile.company_name}"
            if profile.preview_recommended
            else f"I can share an initial direction tailored to {profile.company_name}"
        )
        opportunity = _variant(
            profile,
            (
                "the digital experience could organise all of that better and guide each visit toward the right contact",
                "the website could explain that breadth faster and create a clearer path toward real enquiries",
                "there is an opportunity to connect services, projects and next step into a single experience",
            ),
            "email-opportunity-en",
        )
        body = (
            f"Hi, I was looking at {profile.company_name} and one detail stood out: "
            f"{evidence.safe_claim} {second_detail}"
            f"With that in mind, I think {opportunity}. "
            "I'm Alex, from AstroNexo Studio, and I build digital experiences for businesses "
            "that need to present their value better and turn visits into enquiries. "
            f"If it's a fit, {offer}; and if it's not the right time, no worries."
        )
    else:
        offer = (
            f"puedo enseñarte una preview breve de cómo lo enfocaría para {profile.company_name}"
            if profile.preview_recommended
            else f"puedo compartirte una dirección inicial pensada para {profile.company_name}"
        )
        opportunity = _variant(
            profile,
            (
                "la experiencia digital podría ordenar mejor todas esas áreas y llevar cada visita al contacto adecuado",
                "la web podría explicar esa amplitud más rápido y crear un camino más claro hacia consultas reales",
                "hay una oportunidad para conectar mejor servicios, proyectos y siguiente paso en una sola experiencia",
            ),
            "email-opportunity-es",
        )
        body = (
            f"Hola, estuve revisando {profile.company_name} y hubo un detalle muy claro: "
            f"{evidence.safe_claim} {second_detail}"
            f"Con esa base, creo que {opportunity}. "
            "Soy Alex, de AstroNexo Studio, y trabajo experiencias digitales para negocios "
            "que necesitan presentar mejor su valor y convertir visitas en consultas. "
            f"Si te encaja, {offer}; y si no es el momento, no pasa nada."
        )

    preview = _email_preview(profile.company_name, language) if profile.preview_recommended else None
    evidence_ids = tuple(item.evidence_id for item in pair)
    return MessageDraft(
        channel="email",
        subject=_email_subject(profile.company_name, language),
        body=body,
        evidence_ids=evidence_ids,
        preview=preview,
        language=language,
    )


def generate_whatsapp(profile: BanqaProfile, language: str = "es") -> MessageDraft:
    language = _normalize_language(language)
    usable = _ensure_generation_allowed(profile)
    evidence = _pick_whatsapp_evidence(usable)

    if language == "pt-pt":
        opportunity = _variant(
            profile,
            (
                "Com essa amplitude, o site podia conduzir melhor da primeira impressão ao pedido de contacto.",
                "Acho que esse valor podia ficar mais claro para quem chega e ainda não conhece todas as áreas.",
                "Vejo margem para ligar melhor a força visual ao próximo passo do cliente.",
            ),
            "wa-opportunity-pt",
        )
        cta = _variant(
            profile,
            (
                "Posso partilhar uma direção curta por aqui?",
                "Faz sentido mostrar-lhe uma ideia inicial?",
                "Quer que lhe envie o raciocínio em duas linhas?",
            ),
            "wa-cta-pt",
        )
        body = (
            f"Olá, vi a {profile.company_name} e reparei nisto:\n"
            f"{evidence.safe_claim}\n"
            f"{opportunity}\n"
            f"{cta}"
        )
    elif language == "en":
        opportunity = _variant(
            profile,
            (
                "With that breadth, the site could lead better from first impression to a real enquiry.",
                "I think that value could come across more clearly to someone who lands without knowing every area.",
                "There's room to connect the visual strength to the customer's next step.",
            ),
            "wa-opportunity-en",
        )
        cta = _variant(
            profile,
            (
                "Can I share a short direction here?",
                "Would it make sense to show you an initial idea?",
                "Want me to send you the reasoning in two lines?",
            ),
            "wa-cta-en",
        )
        body = (
            f"Hi, I saw {profile.company_name} and one thing caught my eye:\n"
            f"{evidence.safe_claim}\n"
            f"{opportunity}\n"
            f"{cta}"
        )
    else:
        opportunity = _variant(
            profile,
            (
                "Con esa amplitud, la web podría llevar mejor de la primera impresión a una consulta concreta.",
                "Creo que ese valor podría quedar más claro para quien llega sin conocer todas las áreas.",
                "Ahí veo margen para conectar mejor la fuerza visual con el siguiente paso del cliente.",
                "Con un poco de orden, la web podría transmitir el nivel real del negocio y traer más consultas.",
                "Pienso que la web podría estar a la altura de lo que ya hacéis y convertir mejor las visitas.",
                "Hay margen para que la web acompañe mejor a vuestra marca y guíe hacia el contacto.",
            ),
            "wa-opportunity-es",
        )
        cta = _variant(
            profile,
            (
                "¿Te comparto una dirección breve por aquí?",
                "¿Tiene sentido que te enseñe una idea inicial?",
                "¿Quieres que te mande el razonamiento en dos líneas?",
                "¿Te paso una mini idea visual sin compromiso?",
                "¿Le echamos un ojo a una primera dirección, sin más?",
            ),
            "wa-cta-es",
        )
        body = (
            f"Hola, vi {profile.company_name} y me fijé en esto:\n"
            f"{evidence.safe_claim}\n"
            f"{opportunity}\n"
            f"{cta}"
        )

    return MessageDraft(
        channel="whatsapp",
        body=body,
        evidence_ids=(evidence.evidence_id,),
        preview=None,
        language=language,
    )


def generate_instagram(profile: BanqaProfile, language: str = "es") -> MessageDraft:
    language = _normalize_language(language)
    usable = _ensure_generation_allowed(profile)
    evidence = _pick_instagram_evidence(usable)

    if language == "pt-pt":
        body = (
            f"Olá, ao ver o perfil da {profile.company_name} reparei nisto: "
            f"{evidence.safe_claim} Acho que o site podia ordenar melhor essa amplitude e "
            "transformá-la em pedidos de contacto mais claros. Se fizer sentido, partilho "
            "uma direção inicial por aqui."
        )
    elif language == "en":
        body = (
            f"Hi, looking at {profile.company_name}'s profile this caught my eye: "
            f"{evidence.safe_claim} I think the website could organise that breadth better and "
            "turn it into clearer enquiries. If it's a fit, I can share an initial direction "
            "here; and if it's not the right time, no worries."
        )
    else:
        body = (
            f"Hola, al ver el perfil de {profile.company_name} me llamó la atención esto: "
            f"{evidence.safe_claim} Creo que la web podría ordenar mejor esa amplitud y "
            "convertirla en consultas más claras. Si te encaja, te comparto una dirección "
            "inicial por aquí."
        )

    return MessageDraft(
        channel="instagram",
        body=body,
        evidence_ids=(evidence.evidence_id,),
        preview=None,
        language=language,
    )


__all__ = ["generate_email", "generate_whatsapp", "generate_instagram"]
