//! Small, reviewed concept-to-card graph for indirect study questions.
//! An edge only changes ordering; the card text and citation remain authoritative.

struct Concept {
    cues: &'static [&'static str],
    cards: &'static [(&'static str, f64)],
}

const CONCEPTS: &[Concept] = &[
    Concept {
        cues: &["defeito", "volte", "nova versao"],
        cards: &[("eng-regressao", 0.18), ("rc-acao", 0.03)],
    },
    Concept {
        cues: &["telefone", "historico", "depuracao"],
        cards: &[("logs", 0.18), ("eng-log", 0.08)],
    },
    Concept {
        cues: &["escola", "perder", "exposto"],
        cards: &[("tm-ativo", 0.16), ("tm-risco", 0.05)],
    },
    Concept {
        cues: &["nome", "site", "ip"],
        cards: &[("net-dns", 0.16), ("net-cache", 0.03)],
    },
    Concept {
        cues: &["portaria", "documento", "sala"],
        cards: &[("acesso", 0.16), ("id-minimo", 0.04)],
    },
    Concept {
        cues: &["hipotese", "causa", "comprovada"],
        cards: &[("rc-hipotese", 0.16), ("rc-fatores", 0.03)],
    },
];

fn normalize(s: &str) -> String {
    s.to_lowercase()
        .chars()
        .map(|c| match c {
            'á' | 'à' | 'â' | 'ã' => 'a',
            'é' | 'ê' => 'e',
            'í' => 'i',
            'ó' | 'ô' | 'õ' => 'o',
            'ú' | 'ü' => 'u',
            'ç' => 'c',
            _ => c,
        })
        .collect()
}

pub(super) fn boost(question: &str, card_id: &str) -> f64 {
    let q = normalize(question);
    CONCEPTS
        .iter()
        .filter(|concept| concept.cues.iter().filter(|cue| q.contains(*cue)).count() >= 2)
        .flat_map(|concept| concept.cards.iter())
        .filter(|(id, _)| *id == card_id)
        .map(|(_, weight)| *weight)
        .fold(0.0, f64::max)
}

#[cfg(test)]
mod tests {
    use super::boost;

    #[test]
    fn indirect_question_connects_to_reviewed_card() {
        assert!(
            boost(
                "Como evitar que um defeito já corrigido volte em nova versão?",
                "eng-regressao"
            ) > 0.0
        );
        assert!(
            boost(
                "Posso deixar o telefone completo no histórico de depuração?",
                "logs"
            ) > 0.0
        );
    }

    #[test]
    fn weak_or_unrelated_cues_do_not_change_rank() {
        assert_eq!(boost("O site está lento", "net-dns"), 0.0);
        assert_eq!(boost("O nome do cliente", "net-dns"), 0.0);
    }
}
