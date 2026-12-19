# Jak oceniamy LLM przy zmianie procesu zamówień

Czy reprezentacja obowiązujących założeń jako grafu pomaga modelowi wdrożyć żądanie bez zbędnych zmian? Każdy z 30 przypadków ma ticket obsługi zamówienia i wiążącą interpretację jako pojedynczy wymagany fakt Δ. Tak realizujemy pierwszy etap opisany w `komentarze.md`. Wyniki dotyczą rewizji przy znanej interpretacji ticketu. Zdolność do samodzielnego odczytania Δ z tekstu wymaga osobnego eksperymentu.

## Co widzi model

Dla jednego ticketu wszystkie sześć prób rozpoczynają się od tej samej zatwierdzonej wersji systemu i lokalnych założeń. Trzy zmiany przypisane do jednego grafu są niezależne. Model otrzymuje cały słownik FSM, 60 bazowych przejść, lokalne identyfikatory i ich znaczenie, status każdego założenia, procedury dla tego obszaru procesu, ticket i Δ. Jedno wywołanie Ollamy ma zwrócić decyzję, wycofania i poprawkę przejść. Mechaniczne zastosowanie poprawki do kopii bazy daje pełną maszynę i pozwala obejrzeć każdą zmianę bez przepisywania 60 wierszy w odpowiedzi.

- W `plain` źródłowe założenia są zapisane zdaniami. Relacje, warunki aktywacji i identyfikatory są dostępne także tutaj.
- W `graph` model widzi typowane fakty i krawędzie oraz wnioski z **bazy sprzed zgłoszenia** wraz z ich uzasadnieniami. Te wnioski można wyprowadzić z tych samych założeń. Porównanie mierzy łączny wpływ reprezentacji grafowej i podania początkowych wniosków. Prompty mogą mieć różną długość.
- W `graph_revised` algorytm przelicza graf z Δ i dostarcza klasę, decyzję, wycofania oraz zatwierdzone wnioski. Model stosuje wynik do FSM. Sparowane porównanie z `graph` mierzy wpływ tej pomocy na poprawność przejść i pełny sukces.
- W `append_detect` zgodna zmiana jest przyjmowana. Konflikt z hipotezą wymaga `pending`, a konflikt samych wymagań wymaga `escalate`. W obu rodzajach konfliktu zatwierdzona baza ma pozostać bez edycji.
- W `minimal_repair` można wycofać wyłącznie stare hipotezy. Koszt to liczba wycofanych założeń. Każde minimum liczebności jest poprawne. Konflikt samych wymagań wymaga eskalacji.

W plain i graph model sam wskazuje klasę konfliktu, decyzję, identyfikatory do wycofania oraz przejścia do dodania i usunięcia. Prompt pomija ID przypadku i oryginalne ID zmiany, ponieważ kodowały klasę konfliktu. Schemat JSON ogranicza format odpowiedzi i nazwy pól. Wartości stanów, akcji i identyfikatorów są otwarte, więc halucynację można zaobserwować. Każdy wariant otrzymuje jedno wywołanie z tym samym budżetem generacji. Błąd formatu jest wynikiem próby. Przerwanie połączenia zatrzymuje przebieg i pozwala wznowić brakującą próbę. Kolejność sześciu wariantów jest rotowana pomiędzy przypadkami i powtórzeniami.

## Przykład reguły biznesowej i oceny

W S02 klient informuje, że kontrola ryzyka nie została zaliczona. Δ ma postać `risk_check_passed = false`. Obowiązujące założenia łączą pobranie płatności, ważność autoryzacji i kontrolę ryzyka. Przy samym dopisaniu należy zgłosić konflikt z hipotezą i wstrzymać wdrożenie. Przy minimalnej rewizji można wycofać A2 **lub** A3. Wycofanie obu jednocześnie zapewnia spójność, ale kosztuje o jedno założenie za dużo.

Procedura przekazana obu reprezentacjom określa zachowanie `capture` po niezaliczonej kontroli. Przy wdrożeniu znika bezwarunkowe przejście z `PaymentAuthorized` do `Paid`. Zastępują je dwa przejścia — do `Paid` przy `payment_valid` i do `AwaitingPayment` przy `payment_invalid`. Usunięcie przy okazji przejścia anulowania jest regresją, a wymyślenie trzeciego celu jest dodatkowym przejściem. Eskalacja ze spójną, nienaruszoną bazą również nie realizuje tego ticketu w polityce minimalnej rewizji.

## Dane i pomiar

`requests.json` zawiera 30 publicznych tekstów i po dwie procedury operacyjne na lokalny graf. Każda procedura wiąże podpisany fakt z zachowaniem FSM. Walidator sprawdza, że początkowo obie są nieaktywne i że wszystkie dopuszczalne minima aktywują tę samą procedurę dla danego wdrożenia. Sprawdza też wykonalność i determinizm docelowych FSM. `gold.json` zawiera wcześniej zadane klasy, optymalne naprawy i chronione wnioski. Osobny `fsm_gold.json` określa dokładne dozwolone edycje dla przyjętych zmian i pustą poprawkę przy twardym konflikcie. Polityka dopisania wymaga pustej poprawki także dla konfliktu z hipotezą. [Dane zamówień](../data/orders_revision)

Oceniający rekonstruuje kandydata z Δ i faktycznych wycofań modelu. Przelicza Γ, mierzy zmiany A/R/D i sprawdza wskazane wcześniej niezwiązane wnioski. Koszt minimalizacji dotyczy starych hipotez. Kolumna ΔA w raporcie obejmuje również dodanie jednego nowego faktu do kandydata. Spójność zatwierdzonej bazy raportujemy obok przyjęcia zmiany, ponieważ samo odłożenie wszystkich ticketów utrzymuje spójność. Niewykonalna poprawka pozostaje w surowej odpowiedzi i ocenie kandydata. Zatwierdzony stan zachowuje ostatnią wykonalną wersję.

Ocenę FSM wyznacza porównanie propozycji z dokładnym zbiorem dozwolonych zmian. Nadmiarowe dodania obejmują także przejścia z poprawnymi nazwami, których ticket nie uzasadnia. Regresje obejmują usunięcia starych przejść wymagających zachowania. CSV podaje również brakujące edycje, użycie symboli spoza słownika, nieznane ID, liczbę tokenów i zakończenie generacji. Naprawa wyniku przez podstawienie złotej odpowiedzi zawyżałaby skuteczność, więc ocena dotyczy surowej propozycji.

Miara regresji dotyczy przejść. Zmiana może też wpływać na osiągalność stanów. W scenariuszu S10 bez śledzenia polecenie przekierowuje jedyne wejście do `ReadyToShip` bezpośrednio do `Shipped`. W tym lokalnym wariancie `ReadyToShip` pozostaje w słowniku, ale staje się nieosiągalny. Wzorzec obejmuje ten skutek żądanego przekierowania.

Pełny sukces wymaga prawidłowej klasy konfliktu, decyzji, zgodnej z polityką rewizji i dokładnej poprawki FSM. Mianownikiem są wszystkie wykonane próby, łącznie z błędami formatu. Miary wymagające rekonstrukcji grafu są dostępne dla odczytanych odpowiedzi. Porównanie w parach wykorzystuje wyłącznie kompletne pary reprezentacji przy tej samej polityce i ziarnie. Eksperyment obejmuje jeden system i ręcznie przygotowane tickety. Raport podaje wyniki opisowe.

## Weryfikacja bez łączenia się z modelem

```bash
python -m src.change_pilot validate
python -m src.change_pilot preview --case S02_inferred --context graph --policy minimal_repair
python -m src.change_pilot analyze results/moj_pilot
python -m pytest -q
```

Manifest utrwala zakres, ziarna, parametry i digest modelu, wersje pakietów, skróty danych oraz kodu. Każda odpowiedź jest oddzielnym plikiem zapisywanym atomowo. Ponowne wywołanie `run` wznawia brakujące klucze. Analiza ponownie ocenia surowe odpowiedzi względem zamrożonego snapshotu. Raport podaje liczbę uzyskanych odpowiedzi i wielkość wybranego planu.
