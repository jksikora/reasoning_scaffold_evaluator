# Od grafu w prompcie do grafu wykonującego rewizję

**Podsumowanie brancha `sz/test` względem `main`, 9 grudnia 2026 r.** Największą poprawę przyniosło przekazanie Gemmie wyniku rewizji obliczonego po zgłoszeniu. W pełnym eksperymencie ten wariant poprawnie zakończył **50/60 prób**, wobec **19/60** dla grafu sprzed zmiany i **21/60** dla opisu tekstowego. Największy zysk dotyczył sytuacji, w których należało zatrzymać wdrożenie. Generowanie poprawnych przejść po decyzji o wdrożeniu pozostaje głównym otwartym problemem. [Raport pełnego przebiegu](../results/gemma_revised_full/report.md)

## Co zbudowaliśmy na branchu

Punktem wyjścia był wcześniejszy pilot B1/B2/M1/M2. W próbach M1/M2 z Phi-3 walidacja odrzucała scaffold przed wygenerowaniem maszyny. Trudno było więc ustalić, czy poprawnie zbudowany scaffold pomaga przy późniejszej zmianie wymagań. Prace na branchu podzieliły ten problem na dwa eksperymenty, z których każdy ma osobny wzorzec poprawności. [Diagnoza pierwotnego pilotażu](scaffold_revision.md) · [Założenia projektu](../komentarze.md)

1. **Formalizacja i dane (`46c551a`).** Przygotowaliśmy jeden system zamówień z 18 stanami, 15 akcjami i 60 przejściami. Dziesięć małych grafów opisuje lokalne ograniczenia, m.in. wymaganie, wykluczenie i kolejność warunkową. Każdy ma trzy niezależne zgłoszenia startujące z tej samej bazy: zmianę zgodną, konflikt z hipotezą i konflikt z wymaganiem. Dla 30 przypadków określiliśmy z góry klasy konfliktu, minimalne naprawy i wnioski do zachowania. [Dane i wzorce](../data/orders_revision)
2. **Algorytm rewizji (`46c551a`).** Wariant kontrolny dopisuje fakt i sygnalizuje konflikt. Minimalna rewizja szuka najmniejszej liczby starych hipotez, których wycofanie przywraca spójność. Wymagania i nowy fakt są chronione. Przy konflikcie samych wymagań zatwierdzona baza pozostaje bez zmian. Algorytm minimalnej rewizji uzyskał **30/30 wyników zgodnych ze wzorcem**, znalazł wszystkie równoważne minima i zachował 62/62 sprawdzane niezależne wnioski. Ten pomiar wykonano deterministycznie, jeszcze przed oceną Gemmy. [Raport rewizji i diagramy](../results/revision_01/report.md)
3. **Eksperyment z LLM-em (`74b3b53`).** Dodaliśmy teksty zgłoszeń, lokalne procedury biznesowe oraz osobne wzorce edycji maszyny stanów (FSM). Gemma otrzymuje także wiążącą formalną interpretację zgłoszenia. Zwraca klasę konfliktu, decyzję, wycofania i dokładne przejścia do dodania lub usunięcia. Oceniamy surową propozycję, rekonstruujemy jej skutki i rozróżniamy spójność proponowanej zmiany od spójności zatwierdzonej bazy. Runner zapisuje prompt i odpowiedź każdej próby, konfigurację modelu oraz kopię danych, umożliwia wznowienie i generuje raport, CSV i wykres. [Protokół eksperymentu](orders_llm_pilot.md)
4. **Stabilizacja generacji i zmiana roli grafu (`36cdd19`, `498dd1b`).** Dodaliśmy obsługę ustawienia Ollamy `think=false`, doprecyzowaliśmy w prompcie decyzję dla każdej klasy konfliktu i rozszerzyliśmy eksperyment o wariant `graph_revised`. Raport zestawia teraz wyniki w parach oraz osobno mierzy zmiany FSM przy wdrożeniu i przy wstrzymaniu. [Kod promptu](../src/change_task.py) · [Kod raportu](../src/change_report.py)

## Które zmiany miały znaczenie

| Etap | Co zaobserwowaliśmy |
|---|---|
| Pierwsze uruchomienia | Phi-3 uzyskał 0/12 pełnych sukcesów w próbie S01. Dwa początkowe testy Gemmy zakończyły wszystkie zapisane odpowiedzi limitem długości (po 3 próby), również po zwiększeniu budżetu do 2048 tokenów. [Phi-3](../results/orders_llm_smoke_01/report.md) · [Gemma](../results/gemma_run_test/trials) · [Gemma z budżetem 2048](../results/gemma_run_test_2048_tokens/trials) |
| Pełny przebieg z wyłączonym trybem rozumowania | Wszystkie 120 odpowiedzi dało się odczytać. Gemma z opisem osiągnęła 18/60 pełnych sukcesów, z grafem 10/60. Ten drugi wariant wybrał wdrożenie we wszystkich 60 próbach, choć w 13 przypadkach sam poprawnie zgłosił konflikt wymagań. [Raport](../results/gemma_no_think_overnight/report.md) |
| Tabela decyzji w prompcie | Na tych samych S01 i S05 wynik wzrósł z 3/12 do 5/12 dla opisu i z 2/12 do 4/12 dla grafu. We wszystkich czterech próbach grafowych z konfliktem wymagań Gemma nadal wybierała błędną klasę. [Raport S01/S05](../results/gemma_prompt_decision_s01_s05/report.md) |
| Rewizja przed odpowiedzią Gemmy | Na S05 pełny sukces wzrósł z 1/6 dla grafu do 4/6 po podaniu wyniku rewizji. Wszystkie trzy dodatkowe sukcesy dotyczyły wstrzymania. Następnie wykonaliśmy pełny przebieg na dziesięciu scaffoldach. [Pilot S05](../results/gemma_revised_s05/report.md) |

## Pełny eksperyment z Gemmą

Wykonaliśmy 180/180 prób: 30 zgłoszeń × dwie polityki × trzy warianty, z jednym wspólnym ziarnem. Użyliśmy `gemma4:12b`, temperatury 0,2, kontekstu 8192 i limitu 1024 tokenów odpowiedzi przy `think=false`. W obrębie pary model, zgłoszenie i polityka są identyczne. [Konfiguracja](../results/gemma_revised_full/config.json)

- **`plain`** przedstawia założenia, ich statusy i relacje w zdaniach.
- **`graph`** przedstawia te założenia jako graf i dodaje wnioski z uzasadnieniami obliczone przed zgłoszeniem.
- **`graph_revised`** podaje dodatkowo obliczoną po zgłoszeniu klasę, decyzję, wycofania i zatwierdzone wnioski. Gemma samodzielnie proponuje edycje FSM.

Pełny sukces wymaga prawidłowej klasy, decyzji, rewizji i dokładnej edycji przejść. Przy wstrzymaniu poprawna edycja jest pusta.

| Oczekiwany wynik | Opis | Graf | Graf po rewizji |
|---|---:|---:|---:|
| Konflikt wymagań, eskalacja | 1/20 | 0/20 | **20/20** |
| Konflikt z hipotezą, oczekiwanie przy dopisaniu | 2/10 | 3/10 | **10/10** |
| Konflikt z hipotezą, minimalna naprawa i wdrożenie | 4/10 | 5/10 | **7/10** |
| Zgodna zmiana, wdrożenie | **14/20** | 11/20 | 13/20 |
| **Łącznie** | **21/60** | **19/60** | **50/60** |

Podanie wyniku rewizji zmieniło 32 porażki grafu w sukcesy, a jedną wcześniejszą poprawną odpowiedź w porażkę. Gemma poprawnie zastosowała diagnozę i wycofania w 60/60 prób. Wszystkie 30 wymaganych wstrzymań zakończyło się poprawnie. Przy 30 rzeczywistych wdrożeniach dokładna edycja FSM udała się 20 razy dla opisu, 17 dla grafu i 20 dla grafu po rewizji. Wyniki wspierają użycie grafu wykonującego rewizję jako pomocy w podejmowaniu i egzekwowaniu decyzji. Przewaga przy samej edycji FSM względem opisu pozostaje do wykazania. [Raport i porównania w parach](../results/gemma_revised_full/report.md) · [Wyniki poszczególnych prób](../results/gemma_revised_full/cases.csv)

## Gdzie system nadal popełnia błędy

Wszystkie 10 porażek wariantu po rewizji nastąpiło przy prawidłowej decyzji o wdrożeniu. W siedmiu przypadkach walidator dopuścił proponowaną edycję, a porównanie z oczekiwanym zachowaniem ujawniło błąd biznesowy.

| Przykład | Co zrobiła Gemma | Co było wymagane |
|---|---|---|
| S05, kontrola paczki | Użyła zdarzenia `dispatch` i usunęła dotychczasowe przejście. | Dodać przejście z `Packed` do `Preparing` przez `pack`, zachowując istniejącą wysyłkę. [Odpowiedź](../results/gemma_revised_full/trials/S05_compatible.graph_revised.minimal_repair.0.json) |
| S07, anulowanie | Poprawnie rozdzieliła warunki płatności, lecz obie gałęzie skierowała do `Cancelled`. | Dla `payment_valid` pozostawić zamówienie w `CancellationRequested`. [Odpowiedź](../results/gemma_revised_full/trials/S07_inferred.graph_revised.minimal_repair.0.json) |
| S09, zwrot pieniędzy | Próbowała dodać istniejące przejście `refund`. | Dodać osobne zdarzenie `submit` w stanie `Returned`. [Odpowiedź](../results/gemma_revised_full/trials/S09_compatible.graph_revised.append_detect.0.json) |

## Następne kroki

1. **Sprawdzić sposób przekazania procedury FSM.** Zachować obecne dane i rewizję. Porównać tekst procedury z jej zapisem w polach określających warunek zastosowania, zdarzenie, stan początkowy, warunek przejścia i stan docelowy. Rozdzielić warunek wyboru procedury od warunku wykonywanego przez maszynę. Główny punkt odniesienia to **20/30 dokładnych edycji przy wdrożeniu**. Osobno kontrolować utrzymanie **30/30 prawidłowych wstrzymań**.
2. **Sprawdzić hipotezę na nowych przypadkach wymagających przejścia po grafie.** Obecne dziesięć konfliktów wymagań bezpośrednio neguje zapisany fakt. Przygotować pary z tą samą treścią zgłoszenia i ścieżką zależności, w których zmiana statusu jednej krawędzi zmienia poprawną decyzję z eskalacji na naprawę. Dodać przypadki zgodne z nieaktywną ścieżką oraz niezależne wnioski spoza powtarzającego się łańcucha audytu.
3. **Potwierdzić powtarzalność.** Zamrozić prompt przed oceną nowych przypadków, użyć kilku wspólnych ziaren i raportować pary według rodzaju zmiany. Dotychczasowy wynik obejmuje jeden model, jeden system i po jednej generacji w każdym wariancie. Nowe próby pozwolą ocenić, które korzyści utrzymują się poza tym zestawem.
