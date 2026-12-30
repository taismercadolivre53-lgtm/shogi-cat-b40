"""Server-side event calendar and per-game mission conditions."""

from copy import deepcopy
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


TIME_ZONE = ZoneInfo("America/Sao_Paulo")


def _event(
    event_id,
    name,
    description,
    difficulty,
    mission,
    condition,
    target=1,
    theme="base",
    background="base-shogi.jpg",
    profile="balanced",
    ai_level="normal",
):
    return {
        "id": event_id,
        "name": name,
        "description": description,
        "difficulty": difficulty,
        "mission": mission,
        "condition": condition,
        "target": target,
        "theme": theme,
        "background": background,
        "profile": profile,
        "ai_level": ai_level,
        "kind": "aleatorio",
    }


RANDOM_EVENTS = (
    _event("aprendiz-sonolento", "Aprendiz Sonolento",
           "Um adversário iniciante faz planos curtos e algumas escolhas subótimas, sem sair das regras.",
           "Aprendiz Sonolento", "Capture pelo menos duas peças da IA antes do seu 20º movimento.",
           "captures_before_move", 2, "soft", profile="sleepy", ai_level="very_easy"),
    _event("espelho-de-jade", "Espelho de Jade",
           "A IA tenta responder com peças do mesmo tipo das que você acabou de usar.",
           "Espelho de Jade", "Promova pelo menos uma peça sua.",
           "promotions", 1, "jade", profile="mirror"),
    _event("furia-carmesim", "Fúria Carmesim",
           "A IA procura xeques, capturas e pressão ofensiva, mantendo a legalidade das jogadas.",
           "Fúria Carmesim", "Dê xeque à IA pelo menos duas vezes.",
           "checks", 2, "crimson", profile="aggressive"),
    _event("muralha-de-ferro", "Muralha de Ferro",
           "A IA prioriza segurança do rei, defesa e proteção das peças importantes.",
           "Muralha de Ferro", "Complete 10 movimentos sem a IA colocar seu Rei em xeque.",
           "moves_without_check", 10, "iron", profile="defensive", ai_level="hard"),
    _event("cacador-do-rei", "Caçador do Rei",
           "A IA procura ameaças contra o rei e força respostas defensivas.",
           "Caçador do Rei", "Escape de um xeque e alcance 25 movimentos sem sofrer xeque-mate.",
           "escape_and_survive", 25, "night", "night-shrine.jpg",
           profile="king_hunter", ai_level="hard"),
    _event("colecionador-de-ouro", "Colecionador de Ouro",
           "A IA valoriza capturas importantes e calcula quando uma troca compensa.",
           "Colecionador de Ouro", "Capture um General de Ouro ou de Prata da IA.",
           "capture_types", 1, "gold", profile="collector"),
    _event("danca-dos-cavalos", "Dança dos Cavalos",
           "A IA procura manobras e ameaças com seus Cavalos.",
           "Dança dos Cavalos", "Capture um Cavalo da IA.",
           "capture_knight", 1, "wind", profile="knights"),
    _event("marcha-dos-peoes", "Marcha dos Peões",
           "A IA avança peões e prepara oportunidades de promoção.",
           "Marcha dos Peões", "Promova pelo menos um Peão seu.",
           "promote_pawn", 1, "field", profile="pawn_advance"),
    _event("senhor-das-gotas", "Senhor das Gotas",
           "A IA procura aproveitar as peças capturadas com drops legais.",
           "Senhor das Gotas", "Solte legalmente no tabuleiro uma peça da sua mão.",
           "drops", 1, "blue", profile="drops"),
    _event("torre-desperta", "Torre Desperta",
           "A IA procura linhas abertas para Torre e Bispo sem descuidar do rei.",
           "Torre Desperta", "Capture a Torre ou o Bispo da IA.",
           "capture_major", 1, "night", "night-shrine.jpg", profile="long_range"),
    _event("guardiao-das-pecas", "Guardião das Peças",
           "A IA evita entregar material e protege suas peças ameaçadas.",
           "Guardião das Peças", "Faça seus primeiros 12 movimentos sem perder a Torre ou o Bispo.",
           "protect_majors", 12, "stone", profile="guardian", ai_level="hard"),
    _event("sacrificio-rubro", "Sacrifício Rubro",
           "A IA aceita sacrifícios táticos quando o cálculo encontra uma oportunidade.",
           "Sacrifício Rubro", "Capture uma peça da IA logo após ela capturar uma sua.",
           "recapture", 1, "crimson", profile="tactical", ai_level="hard"),
    _event("oraculo-das-nove-linhas", "Oráculo das Nove Linhas",
           "A IA analisa mais respostas dentro de um limite de processamento.",
           "Oráculo das Nove Linhas", "Vença a partida ou force um empate pelas regras implementadas.",
           "win_or_draw", 1, "violet", profile="oracle", ai_level="master"),
    _event("relogio-partido", "Relógio Partido",
           "A IA prefere planejamento curto e ritmo rápido, sempre com jogadas legais.",
           "Relógio Partido", "Vença em até 40 movimentos seus.",
           "win_by_move_limit", 40, "sepia", profile="quick", ai_level="easy"),
    _event("vento-errante", "Vento Errante",
           "A IA escolhe de modo imprevisível entre jogadas legais de valor parecido.",
           "Vento Errante", "Dê xeque pelo menos uma vez e capture pelo menos uma peça.",
           "check_and_capture", 1, "wind", "sakura.jpg", profile="wanderer"),
    _event("rei-errante", "Rei Errante",
           "A IA usa o Rei de forma mais ativa quando a posição está segura.",
           "Rei Errante", "Dê xeque à IA sem deixar seu próprio Rei em xeque.",
           "safe_check", 1, "palace", profile="king_roamer"),
    _event("mestre-da-promocao", "Mestre da Promoção",
           "A IA procura oportunidades de promoção e valoriza peças promovidas.",
           "Mestre da Promoção", "Promova duas peças suas.",
           "promotions", 2, "sakura", "sakura.jpg", profile="promoter", ai_level="hard"),
    _event("silencio-das-sombras", "Silêncio das Sombras",
           "A IA prepara ameaças posicionais sem depender apenas de xeques imediatos.",
           "Silêncio das Sombras", "Capture duas peças antes de dar xeque à IA.",
           "quiet_captures", 2, "night", "night-shrine.jpg", profile="quiet"),
    _event("ultima-chama", "Última Chama",
           "A IA protege uma vantagem e procura complicar a posição quando está atrás.",
           "Última Chama", "Vença uma partida após ficar em desvantagem material.",
           "win_after_deficit", 1, "ember", profile="last_flame", ai_level="hard"),
    _event("ritual-das-sete-casas", "Ritual das Sete Casas",
           "A IA alterna entre estratégias a cada sete jogadas próprias.",
           "Ritual das Sete Casas", "Sobreviva a duas mudanças de estratégia e dê xeque depois da segunda.",
           "ritual_check", 1, "ritual", "night-shrine.jpg", profile="ritual", ai_level="hard"),
)


CALENDAR_EVENTS = {
    "ano-novo": _event(
        "ano-novo", "Ano Novo — A Virada do Tabuleiro",
        "A IA inicia o ano com uma estratégia especial e o ambiente recebe um tema comemorativo.",
        "A Virada do Tabuleiro", "Dê dois xeques durante a partida.",
        "checks", 2, "new-year", "new-year.jpg", profile="aggressive",
        ai_level="hard",
    ),
    "carnaval": _event(
        "carnaval", "Carnaval — Festival das Estratégias",
        "A IA alterna entre estratégias agressivas e defensivas durante o festival.",
        "Festival das Estratégias", "Capture três peças durante a partida.",
        "captures", 3, "festival", "summer-festival.jpg", profile="carnival",
        ai_level="normal",
    ),
    "pascoa": _event(
        "pascoa", "Páscoa — O Desafio da Renovação",
        "A IA começa na defensiva e depois procura oportunidades de promoção.",
        "O Desafio da Renovação", "Promova pelo menos uma peça.",
        "promotions", 1, "sakura", "sakura.jpg", profile="renewal",
        ai_level="normal",
    ),
    "halloween": _event(
        "halloween", "Halloween — Noite das Sombras",
        "A IA prepara ameaças posicionais e movimentos difíceis de prever.",
        "Noite das Sombras", "Sobreviva por 20 movimentos sem sofrer xeque-mate.",
        "survive", 20, "night", "night-shrine.jpg", profile="shadows",
        ai_level="hard",
    ),
    "natal": _event(
        "natal", "Natal — Presente do Mestre",
        "A IA prioriza defesa e propõe um desafio estratégico especial.",
        "Presente do Mestre", "Vença a partida depois de capturar uma peça de alto valor.",
        "win_capture_high", 1, "winter", "snow-village.jpg", profile="defensive",
        ai_level="hard",
    ),
}

for number, event in enumerate(RANDOM_EVENTS, 1):
    event["background"] = "events/event-{:02d}-{}.jpg".format(number, event["id"])

for number, event in enumerate(CALENDAR_EVENTS.values(), 1):
    event["background"] = "events/calendar-{:02d}-{}.jpg".format(number, event["id"])


DIFFICULTIES = (
    {"id": "very_easy", "name": "Muito fácil",
     "description": "Escolhas legais simples, com pouca análise."},
    {"id": "easy", "name": "Fácil",
     "description": "Avalia capturas e material com planejamento limitado."},
    {"id": "normal", "name": "Normal",
     "description": "Considera material, respostas e segurança do rei."},
    {"id": "hard", "name": "Difícil",
     "description": "Procura ameaças e combinações com busca maior."},
    {"id": "very_hard", "name": "Muito difícil",
     "description": "Analisa mais respostas e evita entregar peças."},
    {"id": "expert", "name": "Especialista",
     "description": "Busca sequências mais longas com limite de tempo."},
    {"id": "master", "name": "Mestre",
     "description": "Maior força disponível dentro do limite do servidor."},
)


def easter_sunday(year):
    """Return Gregorian Easter Sunday using the Meeus/Jones/Butcher algorithm."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def _calendar_event(local):
    current_date = local.date()
    clock = local.time().replace(tzinfo=None)

    if (
        (current_date.month == 12 and current_date.day == 31
         and clock >= time(23, 45))
        or (current_date.month == 1 and current_date.day == 1
            and clock < time(0, 30))
    ):
        return deepcopy(CALENDAR_EVENTS["ano-novo"])

    easter = easter_sunday(current_date.year)
    carnival = easter - timedelta(days=47)
    if current_date == carnival:
        return deepcopy(CALENDAR_EVENTS["carnaval"])
    if current_date == easter:
        return deepcopy(CALENDAR_EVENTS["pascoa"])
    if current_date.month == 10 and current_date.day == 31:
        return deepcopy(CALENDAR_EVENTS["halloween"])
    if current_date.month == 12 and current_date.day in (24, 25):
        return deepcopy(CALENDAR_EVENTS["natal"])
    return None


def active_event(now=None):
    """Return the shared event for a São Paulo date/time."""
    if now is None:
        local = datetime.now(TIME_ZONE)
    elif now.tzinfo is None:
        local = now.replace(tzinfo=TIME_ZONE)
    else:
        local = now.astimezone(TIME_ZONE)

    calendar = _calendar_event(local)
    if calendar is not None:
        return calendar

    # The daily event is stable for every visitor and changes at local midnight.
    index = (local.date().toordinal() - 1) % len(RANDOM_EVENTS)
    event = deepcopy(RANDOM_EVENTS[index])
    event["date"] = local.date().isoformat()
    return event


def mission_complete(event, stats, winner=None, result=None):
    """Evaluate an event mission from server-recorded match statistics."""
    if not event:
        return False
    condition = event["condition"]
    target = event["target"]
    if condition == "captures_before_move":
        return stats["player_moves"] <= 20 and stats["player_captures"] >= target
    if condition in ("promotions", "checks", "captures", "drops"):
        key = {
            "promotions": "promotions",
            "checks": "checks_given",
            "captures": "player_captures",
            "drops": "player_drops",
        }[condition]
        return stats[key] >= target
    if condition == "moves_without_check":
        return stats["moves_without_ai_check"] >= target
    if condition == "escape_and_survive":
        return stats["escaped_check"] and stats["player_moves"] >= target and not stats["checkmated"]
    if condition == "capture_types":
        return any(piece in ("G", "S") for piece in stats["captured_types"])
    if condition == "capture_knight":
        return "N" in stats["captured_types"]
    if condition == "promote_pawn":
        return stats["promoted_pawns"] >= target
    if condition == "capture_major":
        return any(piece in ("R", "B") for piece in stats["captured_types"])
    if condition == "protect_majors":
        return stats["protected_majors"] and stats["player_moves"] >= target
    if condition == "recapture":
        return stats["recapture_after_ai_capture"]
    if condition == "win_or_draw":
        return winner == "b" or winner is None and result == "repeticao"
    if condition == "win_by_move_limit":
        return winner == "b" and stats["player_moves"] <= target
    if condition == "check_and_capture":
        return stats["checks_given"] >= 1 and stats["player_captures"] >= 1
    if condition == "safe_check":
        return stats["checks_given"] >= target
    if condition == "quiet_captures":
        return stats["quiet_captures"] >= target
    if condition == "win_after_deficit":
        return winner == "b" and stats["material_deficit"]
    if condition == "ritual_check":
        return stats["strategy_changes"] >= 2 and stats["check_after_second_change"]
    if condition == "survive":
        return stats["player_moves"] >= target and not stats["checkmated"]
    if condition == "win_capture_high":
        return winner == "b" and stats["captured_high_value"]
    return False


def mission_progress(event, stats, winner=None, result=None):
    """Return short, server-derived progress text for the active mission."""
    if not event:
        return ""
    condition = event["condition"]
    target = event["target"]
    values = {
        "captures_before_move": "Capturas: {}/{}; movimentos: {}/20".format(
            stats["player_captures"], target, min(stats["player_moves"], 20)
        ),
        "promotions": "Promocoes: {}/{}".format(stats["promotions"], target),
        "promote_pawn": "Peoes promovidos: {}/{}".format(stats["promoted_pawns"], target),
        "checks": "Xeques dados: {}/{}".format(stats["checks_given"], target),
        "captures": "Capturas: {}/{}".format(stats["player_captures"], target),
        "moves_without_check": "Movimentos sem xeque da IA: {}/{}".format(
            stats["moves_without_ai_check"], target
        ),
        "escape_and_survive": "Xeque escapado: {}; movimentos: {}/{}".format(
            "sim" if stats["escaped_check"] else "nao",
            stats["player_moves"], target
        ),
        "capture_types": "Ouro ou prata capturado: {}".format(
            "sim" if any(piece in ("G", "S") for piece in stats["captured_types"]) else "nao"
        ),
        "capture_knight": "Cavalos capturados: {}".format(
            stats["captured_types"].count("N")
        ),
        "drops": "Drops realizados: {}/{}".format(stats["player_drops"], target),
        "capture_major": "Torre ou bispo capturado: {}".format(
            "sim" if any(piece in ("R", "B") for piece in stats["captured_types"]) else "nao"
        ),
        "protect_majors": "Movimentos protegidos: {}/{}".format(
            min(stats["player_moves"], target) if stats["protected_majors"] else 0,
            target
        ),
        "recapture": "Recaptura imediata: {}".format(
            "sim" if stats["recapture_after_ai_capture"] else "nao"
        ),
        "win_or_draw": "Resultado: {}".format(result or "partida em andamento"),
        "win_by_move_limit": "Vitoria: {}; movimentos: {}".format(
            "sim" if winner == "b" else "nao", stats["player_moves"]
        ),
        "check_and_capture": "Xeques: {}; capturas: {}".format(
            stats["checks_given"], stats["player_captures"]
        ),
        "safe_check": "Xeques legais dados: {}/{}".format(
            stats["checks_given"], target
        ),
        "quiet_captures": "Capturas antes do primeiro xeque: {}/{}".format(
            stats["quiet_captures"], target
        ),
        "win_after_deficit": "Vitoria apos desvantagem material: {}".format(
            "sim" if winner == "b" and stats["material_deficit"] else "nao"
        ),
        "ritual_check": "Mudancas de estrategia: {}; xeque apos a segunda: {}".format(
            stats["strategy_changes"],
            "sim" if stats["check_after_second_change"] else "nao"
        ),
        "survive": "Movimentos sobrevividos: {}/{}".format(
            min(stats["player_moves"], target), target
        ),
        "win_capture_high": "Peca de alto valor capturada: {}; vitoria: {}".format(
            "sim" if stats["captured_high_value"] else "nao",
            "sim" if winner == "b" else "nao"
        ),
    }
    return values.get(condition, "")


def strategy_profile(event, ai_moves=0, material_advantage=0, last_player_piece=None):
    """Translate an event personality into evaluation preferences for the AI."""
    if not event:
        return {}
    name = event["profile"]
    profiles = {
        "sleepy": {"mode": "sleepy"},
        "mirror": {"preferred_piece": last_player_piece, "preferred_piece_bonus": 180},
        "aggressive": {"check_bias": 150, "capture_bias": 1.35},
        "defensive": {"king_safety": 1.8, "capture_bias": 0.9},
        "king_hunter": {"check_bias": 120, "capture_bias": 1.2},
        "collector": {"capture_bias": 1.8},
        "knights": {"preferred_piece": "N", "preferred_piece_bonus": 160},
        "pawn_advance": {"pawn_advance": 8, "promotion_bias": 150},
        "drops": {"drop_bias": 120},
        "long_range": {"preferred_piece": "R", "preferred_piece_bonus": 80},
        "guardian": {"king_safety": 1.7, "capture_bias": 0.9},
        "tactical": {"capture_bias": 1.5, "check_bias": 60},
        "oracle": {"king_safety": 1.3, "promotion_value": 1.3},
        "quick": {"capture_bias": 1.15},
        "wanderer": {"mode": "wanderer"},
        "king_roamer": {"king_activity": 90, "king_safety": 0.8},
        "promoter": {"promotion_bias": 200, "promotion_value": 1.8},
        "quiet": {"check_bias": -30, "advancement": 1.2},
        "last_flame": (
            {"check_bias": 120, "capture_bias": 1.4}
            if material_advantage > 0 else
            {"king_safety": 1.7, "capture_bias": 0.9}
        ),
        "ritual": {"mode": "ritual"},
        "carnival": (
            {"check_bias": 100, "capture_bias": 1.3}
            if ai_moves % 2 == 0 else {"king_safety": 1.6}
        ),
        "renewal": (
            {"king_safety": 1.6}
            if ai_moves < 6 else {"promotion_bias": 180, "promotion_value": 1.6}
        ),
        "shadows": {"check_bias": -20, "king_safety": 1.3},
    }
    return profiles.get(name, {})
