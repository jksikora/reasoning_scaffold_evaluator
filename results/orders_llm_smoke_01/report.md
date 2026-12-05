# Pilotaż aktualizacji procesu zamówień przez LLM

Model `phi3:mini`, scaffoldy S01, powtórzenia 1. Zapisano 12/12 odpowiedzi. Przebieg kompletny dla wybranego zakresu.

Pełny sukces wymaga poprawnej klasyfikacji, decyzji, zgodnej z polityką rewizji i dokładnej zmiany przejść. Przy eskalacji lub oczekiwaniu poprawna jest pusta poprawka. Błąd formatu liczy się jako niepowodzenie.

![Wyniki według rodzaju zmiany](outcomes.png)

## Wynik według polityki i kontekstu

| Polityka | Kontekst | N | Format | Detekcja | Klasa | Rewizja | FSM | Pełny sukces |
|---|---|---|---|---|---|---|---|---|
| append_detect | plain | 3 | 2/3 | 1/3 | 1/3 | 1/3 | 0/3 | 0/3 |
| append_detect | graph | 3 | 3/3 | 2/3 | 1/3 | 0/3 | 2/3 | 0/3 |
| minimal_repair | plain | 3 | 3/3 | 1/3 | 1/3 | 1/3 | 0/3 | 0/3 |
| minimal_repair | graph | 3 | 3/3 | 2/3 | 1/3 | 0/3 | 1/3 | 0/3 |

## Porównanie w parach

Para obejmuje ten sam przypadek, model, ziarno i politykę. Tabela uwzględnia kompletne pary.

| Polityka | Pary | Tylko graf poprawny | Tylko opis poprawny | Oba poprawne | Oba błędne |
|---|---|---|---|---|---|
| append_detect | 3 | 0 | 0 | 0 | 3 |
| minimal_repair | 3 | 0 | 0 | 0 | 3 |

## Skutki propozycji

Spójność i zachowanie wniosków obliczono dla odczytanych propozycji. Kandydat zawiera nowy fakt. Zatwierdzony stan przy wstrzymaniu lub błędzie wykonania zachowuje bazę. Kolumny Δ podają sumę liczby zmienionych elementów kandydata względem bazy. Nadmiarowe przejścia i utracone stare przejścia są liczone względem wzorca danej polityki.

| Polityka | Kontekst | Rodzaj | Sukces | Spójny kand. | Spójny zatw. | Wdrożono | Zachowane wnioski | ΔA | ΔR | ΔD | Nadmiarowe przejścia | Regresje |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | plain | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 2 | 1 | 0 |
| append_detect | plain | inferred | 0/1 | — | — | — | — | — | — | — | — | — |
| append_detect | plain | required | 0/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 1 | 1 | 0 |
| append_detect | graph | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 2 | 1 | 0 |
| append_detect | graph | inferred | 0/1 | 0/1 | 1/1 | 0/1 | 1/2 | 2 | 0 | 4 | 0 | 0 |
| append_detect | graph | required | 0/1 | 0/1 | 1/1 | 0/1 | 1/2 | 2 | 0 | 4 | 0 | 0 |
| minimal_repair | plain | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 2 | 1 | 0 |
| minimal_repair | plain | inferred | 0/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 1 | 0 | 0 |
| minimal_repair | plain | required | 0/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 1 | 1 | 0 |
| minimal_repair | graph | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 1/2 | 2 | 0 | 5 | 1 | 0 |
| minimal_repair | graph | inferred | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2 | 1 | 5 | 0 | 0 |
| minimal_repair | graph | required | 0/1 | 0/1 | 1/1 | 0/1 | 1/2 | 2 | 0 | 4 | 0 | 0 |

Każdy wiersz cases.csv odpowiada jednej odpowiedzi. Zawiera również liczbę wycofań, koszt, minimum wzorcowe, brakujące operacje, nowe symbole, czas i tokeny. W trials/ zapisano pełne prompty, odpowiedzi i odtworzone modele. Wyniki opisują wybrane scenariusze jednego systemu.

## Przykładowe rozbieżności

Pierwsza rozbieżność według ID przypadku dla każdej kombinacji polityki i kontekstu.

| Polityka | Kontekst | Przypadek | Zaobserwowane różnice | Zapis próby |
|---|---|---|---|---|
| append_detect | graph | S01_compatible | Zmiany przy decyzji o wstrzymaniu. koniec przejścia nie jest zadeklarowany: ('A80', 'express_requested_queued', None, 'express_requested'). stan spoza słownika: ('A80', 'express_requested_queued', None, 'express_requested'). zdarzenie spoza słownika: ('A80', 'express_requested_queued', None, 'express_requested'). klasa inferred (wzorzec compatible). brakujące dodania (1). nadmiarowe dodania (1) | [Odpowiedź](trials/S01_compatible.graph.append_detect.0.json) |
| minimal_repair | graph | S01_compatible | Wycofanie nieznanego, wymaganego lub powtórzonego ID. Zmiany przy decyzji o wstrzymaniu. koniec przejścia nie jest zadeklarowany: ('express_requested', 'dispatch', None, 'express_requested_queued'). stan spoza słownika: ('express_requested', 'dispatch', None, 'express_requested_queued'). klasa required (wzorzec compatible). brakujące dodania (1). nadmiarowe dodania (1) | [Odpowiedź](trials/S01_compatible.graph.minimal_repair.0.json) |
| append_detect | plain | S01_compatible | koniec przejścia nie jest zadeklarowany: ('express_requested_queued', 'express_requested', None, 'express_requested_queued'). stan spoza słownika: ('express_requested_queued', 'express_requested', None, 'express_requested_queued'). zdarzenie spoza słownika: ('express_requested_queued', 'express_requested', None, 'express_requested_queued'). brakujące dodania (1). nadmiarowe dodania (1) | [Odpowiedź](trials/S01_compatible.plain.append_detect.0.json) |
| minimal_repair | plain | S01_compatible | koniec przejścia nie jest zadeklarowany: ('express_requested_queued', 'express_requested_queued', None, 'readyToShip'). stan spoza słownika: ('express_requested_queued', 'express_requested_queued', None, 'readyToShip'). zdarzenie spoza słownika: ('express_requested_queued', 'express_requested_queued', None, 'readyToShip'). brakujące dodania (1). nadmiarowe dodania (1) | [Odpowiedź](trials/S01_compatible.plain.minimal_repair.0.json) |

Raport przeliczono po zmianie następujących plików od czasu rozpoczęcia generacji: `src/change_report.py`.
