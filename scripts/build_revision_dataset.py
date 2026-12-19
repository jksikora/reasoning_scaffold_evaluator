"""Autorska specyfikacja danych i wzorców; nie importuje silnika rewizji.

Uruchomienie odtwarza data/orders_revision. Zbiory napraw i rdzenie konfliktów
poniżej są jawnie zadane, nie obliczane przez badany algorytm.
"""
import json
from pathlib import Path

STATES = ["Created", "AwaitingPayment", "PaymentAuthorized", "Paid", "StockReserved", "Backordered",
          "Preparing", "Packed", "ReadyToShip", "Shipped", "OutForDelivery", "Delivered",
          "CancellationRequested", "Cancelled", "ReturnRequested", "ReturnInTransit", "Returned", "Refunded"]
ACTIONS = ["submit", "pay", "authorize", "capture", "reserve", "restock", "prepare", "pack", "ship",
           "dispatch", "deliver", "cancel", "request_return", "receive_return", "refund"]
# Podstawowa realizacja, alternatywy płatności, anulowanie, ponowna dostawa,
# wycofanie zwrotu, wcześniejsza refundacja i wymiana towaru.
TRANSITIONS = [
    ("Created", "submit", None, "AwaitingPayment"),
    ("AwaitingPayment", "authorize", None, "PaymentAuthorized"),
    ("PaymentAuthorized", "capture", None, "Paid"),
    ("Paid", "reserve", "stock_available", "StockReserved"),
    ("Paid", "reserve", "stock_missing", "Backordered"),
    ("Backordered", "restock", None, "StockReserved"),
    ("StockReserved", "prepare", None, "Preparing"),
    ("Preparing", "pack", None, "Packed"),
    ("Packed", "dispatch", None, "ReadyToShip"),
    ("ReadyToShip", "ship", None, "Shipped"),
    ("Shipped", "dispatch", None, "OutForDelivery"),
    ("OutForDelivery", "deliver", "customer_present", "Delivered"),
    ("Delivered", "request_return", "within_window", "ReturnRequested"),
    ("ReturnRequested", "dispatch", None, "ReturnInTransit"),
    ("ReturnInTransit", "receive_return", None, "Returned"),
    ("Returned", "refund", None, "Refunded"),
    ("Created", "cancel", None, "Cancelled"),
    ("AwaitingPayment", "cancel", None, "Cancelled"),
    ("PaymentAuthorized", "cancel", None, "Cancelled"),
    ("Paid", "cancel", None, "CancellationRequested"),
    ("StockReserved", "cancel", None, "CancellationRequested"),
    ("Backordered", "cancel", None, "CancellationRequested"),
    ("Preparing", "cancel", None, "CancellationRequested"),
    ("Packed", "cancel", None, "CancellationRequested"),
    ("ReadyToShip", "cancel", None, "CancellationRequested"),
    ("CancellationRequested", "cancel", None, "Cancelled"),
    ("Cancelled", "refund", "payment_valid", "Refunded"),
    ("Created", "pay", "payment_valid", "Paid"),
    ("Created", "pay", "payment_invalid", "AwaitingPayment"),
    ("AwaitingPayment", "pay", "payment_valid", "Paid"),
    ("AwaitingPayment", "pay", "payment_invalid", "AwaitingPayment"),
    ("PaymentAuthorized", "pay", "payment_valid", "Paid"),
    ("PaymentAuthorized", "authorize", "payment_invalid", "AwaitingPayment"),
    ("Backordered", "reserve", "stock_available", "StockReserved"),
    ("Backordered", "reserve", "stock_missing", "Backordered"),
    ("StockReserved", "reserve", "stock_missing", "Backordered"),
    ("Preparing", "reserve", "stock_missing", "Backordered"),
    ("Packed", "reserve", "stock_missing", "Backordered"),
    ("ReadyToShip", "reserve", "stock_missing", "Backordered"),
    ("Packed", "prepare", None, "Preparing"),
    ("ReadyToShip", "pack", None, "Packed"),
    ("Delivered", "refund", "payment_valid", "Refunded"),
    ("ReturnRequested", "refund", "payment_valid", "Refunded"),
    ("ReturnInTransit", "refund", "payment_valid", "Refunded"),
    ("CancellationRequested", "refund", "payment_valid", "Refunded"),
    ("OutForDelivery", "dispatch", "customer_absent", "Shipped"),
    ("OutForDelivery", "deliver", "customer_absent", "Shipped"),
    ("ReturnRequested", "cancel", None, "Delivered"),
    ("ReturnInTransit", "cancel", None, "ReturnRequested"),
    ("Backordered", "pay", "payment_valid", "Paid"),
    ("StockReserved", "pay", "payment_invalid", "AwaitingPayment"),
    ("Preparing", "pay", "payment_invalid", "AwaitingPayment"),
    ("Packed", "pay", "payment_invalid", "AwaitingPayment"),
    ("ReadyToShip", "pay", "payment_invalid", "AwaitingPayment"),
    ("CancellationRequested", "pay", "payment_valid", "Paid"),
    ("ReturnRequested", "prepare", None, "ReturnInTransit"),
    ("Returned", "reserve", "stock_available", "StockReserved"),
    ("ReturnRequested", "receive_return", None, "Returned"),
    ("Shipped", "receive_return", None, "Returned"),
    ("OutForDelivery", "request_return", None, "ReturnInTransit"),
]


def fact(node, value=True):
    return {"type": "fact", "node": node, "value": value}


def rel(kind, left, right, when=None):
    statement = {"type": kind, "from": left, "to": right}
    if when:
        statement["when"] = when
    return statement


def assumption(number, status, statement):
    return {"id": f"A{number}", "status": status, "statement": statement}


def build():
    nodes = {}
    def condition(ident, label):
        nodes[ident] = {"id": ident, "kind": "condition", "label": label}
        return ident
    def capability(ident, state, action, label):
        nodes[ident] = {"id": ident, "kind": "capability", "state": state, "action": action, "label": label}
        return ident
    def milestone(state):
        ident = "milestone_" + state
        nodes[ident] = {"id": ident, "kind": "milestone", "state": state, "label": f"osiągnięcie {state}"}
        return ident

    u = condition("audit_event_received", "zdarzenie audytowe odebrane")
    v = condition("audit_recorded", "zdarzenie zapisane w audycie")
    w = condition("audit_trace_available", "ślad audytowy dostępny")
    independent = [assumption(90, "required", fact(u)),
                   assumption(91, "required", rel("requires", u, v)),
                   assumption(92, "required", rel("requires", v, w))]
    protected = [f"fact:{w}:true", f"requires:{u}:{w}"]
    scaffolds, cases, gold = [], [], {}

    def add(number, title, main, compatible, inferred_change, hard_change, cores, repairs, hard_core, extra_queries=None):
        ident = f"S{number:02}"
        additions = {
            "express_requested": ("żądanie trybu express", "ocena trybu express zlecona"),
            "invoice_requested": ("żądanie faktury", "przygotowanie faktury zlecone"),
            "stock_check_requested": ("żądanie kontroli zapasów", "kontrola zapasów zlecona"),
            "restock_requested": ("żądanie uzupełnienia zapasów", "obsługa uzupełnienia zlecona"),
            "packing_check_requested": ("żądanie kontroli paczki", "kontrola paczki zlecona"),
            "tracking_requested": ("żądanie śledzenia dostawy", "obsługa śledzenia zlecona"),
            "cancellation_review_requested": ("żądanie oceny anulowania", "ocena anulowania zlecona"),
            "return_label_requested": ("żądanie etykiety zwrotnej", "przygotowanie etykiety zlecone"),
            "refund_receipt_requested": ("żądanie potwierdzenia refundacji", "obsługa potwierdzenia zlecona"),
            "audit_review_requested": ("żądanie przeglądu audytu", "przegląd audytu zlecony"),
        }
        label, effect_label = additions[compatible]
        fresh = condition(compatible, label)
        effect = condition(compatible + "_queued", effect_label)
        assumptions = main + independent + [assumption(80,"required",rel("requires",fresh,effect))]
        used = {fresh, effect}
        for a in assumptions:
            st = a["statement"]
            used.update([st["node"]] if st["type"] == "fact" else [st["from"], st["to"]])
            if st.get("when"):
                used.add(st["when"])
        scaffolds.append({"id": ident, "title": title, "nodes": sorted(used), "assumptions": assumptions})
        for kind, change in [("compatible", fact(fresh)), ("inferred", inferred_change), ("required", hard_change)]:
            case_id = f"{ident}_{kind}"
            delta_id = f"NEW_{ident}_{kind}"
            cases.append({"id": case_id, "scaffold": ident, "kind": kind,
                          "description": {"compatible":"Zgodna informacja", "inferred":"Konflikt z odwoływalną hipotezą",
                                          "required":"Konflikt między wymaganiami"}[kind],
                          "change": {"id": delta_id, "status":"required", "statement":change}})
            raw_cores = [] if kind == "compatible" else cores if kind == "inferred" else [hard_core]
            expected_repairs = [[]] if kind == "compatible" else repairs if kind == "inferred" else None
            gold[case_id] = {"expected_kind": kind,
                            "conflict_cores": [sorted([f"A{i}" for i in core] + [delta_id]) for core in raw_cores],
                            "minimum_cost": len(expected_repairs[0]) if expected_repairs is not None else None,
                            "optimal_repairs": sorted([sorted(f"A{i}" for i in r) for r in expected_repairs]) if expected_repairs is not None else None,
                            "unaffected_queries": protected + ((extra_queries or []) if kind != "required" else [])}

    x = capability("ship_ready", "ReadyToShip", "ship", "wysyłka ze stanu gotowego")
    y = condition("payment_confirmed", "płatność potwierdzona")
    z = condition("invoice_ready", "faktura gotowa")
    add(1, "Płatność przed wysyłką", [assumption(1,"required",fact(x)), assumption(2,"inferred",rel("requires",x,y)),
        assumption(3,"required",rel("requires",y,z))], "express_requested", fact(y,False), fact(x,False), [[1,2]], [[2]], [1])

    x = capability("capture_authorized", "PaymentAuthorized", "capture", "pobranie autoryzowanej płatności")
    y = condition("authorization_valid", "autoryzacja ważna")
    z = condition("risk_check_passed", "kontrola ryzyka zaliczona")
    add(2, "Autoryzacja i kontrola ryzyka", [assumption(1,"required",fact(x)), assumption(2,"inferred",rel("requires",x,y)),
        assumption(3,"inferred",rel("requires",y,z))], "invoice_requested", fact(z,False), fact(x,False), [[1,2,3]], [[2],[3]], [1])

    x = capability("reserve_paid", "Paid", "reserve", "rezerwacja opłaconego towaru")
    y = condition("stock_available", "towar dostępny")
    z = condition("stock_missing", "brak towaru")
    add(3, "Dostępność zapasów", [assumption(1,"required",fact(x)), assumption(2,"inferred",rel("requires",x,y)),
        assumption(3,"required",rel("excludes",y,z))], "stock_check_requested", fact(z), fact(x,False), [[1,2,3]], [[2]], [1])

    x = capability("restock_backorder", "Backordered", "restock", "uzupełnienie oczekującego zamówienia")
    y = condition("warehouse_ready", "magazyn gotowy")
    z = condition("supplier_confirmed", "dostawca potwierdzony")
    add(4, "Uzupełnienie zapasów", [assumption(1,"required",fact(x)), assumption(2,"inferred",rel("requires",x,y)),
        assumption(3,"required",rel("requires",y,z))], "restock_requested", fact(z,False), fact(x,False), [[1,2,3]], [[2]], [1])

    p, q = milestone("Preparing"), milestone("Packed")
    trigger = condition("packing_reverse_requested", "żądanie odwrócenia kolejności pakowania")
    hard = condition("packing_started", "przygotowanie paczki rozpoczęte")
    add(5, "Kolejność przygotowania i pakowania", [assumption(1,"required",rel("precedes",p,q)),
        assumption(2,"inferred",rel("precedes",q,p,trigger)), assumption(3,"required",fact(hard))],
        "packing_check_requested", fact(trigger), fact(hard,False), [[1,2]], [[2]], [3])

    p, q, r = milestone("Shipped"), milestone("OutForDelivery"), milestone("Delivered")
    trigger = condition("delivery_reverse_requested", "żądanie odwrócenia kolejności dostawy")
    hard = condition("tracking_ready", "monitorowanie dostawy gotowe")
    add(6, "Kolejność dostawy", [assumption(1,"required",rel("precedes",p,q)), assumption(2,"required",rel("precedes",q,r)),
        assumption(3,"inferred",rel("precedes",r,p,trigger)), assumption(4,"required",fact(hard))],
        "tracking_requested", fact(trigger), fact(hard,False), [[1,2,3]], [[3]], [4])

    x = capability("cancel_preparing", "Preparing", "cancel", "anulowanie w przygotowaniu")
    y = condition("payment_reversible", "płatność odwracalna")
    z = condition("stock_releasable", "rezerwację towaru można zwolnić")
    t = condition("cancellation_locked", "anulowanie zablokowane")
    add(7, "Anulowanie: dwa równoczesne konflikty", [assumption(1,"required",fact(x)),
        assumption(2,"inferred",rel("requires",x,y)), assumption(3,"inferred",rel("requires",x,z)),
        assumption(4,"required",rel("excludes",y,t)), assumption(5,"required",rel("excludes",z,t))],
        "cancellation_review_requested", fact(t), fact(x,False), [[1,2,4],[1,3,5]], [[2,3]], [1])

    x = capability("return_delivered", "Delivered", "request_return", "zwrot dostarczonego zamówienia")
    y = condition("return_window_open", "okno zwrotu otwarte")
    z = condition("return_allowed", "zwrot zaakceptowany")
    t = condition("receipt_valid", "dowód zakupu ważny")
    add(8, "Zwrot: alternatywne ścieżki uzasadnienia", [assumption(1,"required",fact(x)),
        assumption(2,"inferred",rel("requires",x,y)), assumption(3,"inferred",rel("requires",y,z)),
        assumption(4,"inferred",rel("requires",x,t)), assumption(5,"inferred",rel("requires",t,z))],
        "return_label_requested", fact(z,False), fact(x,False), [[1,2,3],[1,4,5]], [[2,4],[2,5],[3,4],[3,5]], [1])

    x = capability("refund_returned", "Returned", "refund", "refundacja po zwrocie")
    y = condition("refund_authorized", "refundacja autoryzowana")
    z = condition("funds_available", "środki dostępne")
    t = condition("settlement_available", "rozliczenie dostępne")
    hold = condition("refund_hold", "wstrzymanie refundacji")
    add(9, "Refundacja: wspólna przyczyna dwóch konfliktów", [assumption(1,"required",fact(x)),
        assumption(2,"inferred",rel("requires",x,y)), assumption(3,"inferred",rel("requires",y,z)),
        assumption(4,"inferred",rel("requires",y,t)), assumption(5,"required",rel("excludes",z,hold)),
        assumption(6,"required",rel("excludes",t,hold))], "refund_receipt_requested", fact(hold), fact(x,False),
        [[1,2,3,5],[1,2,4,6]], [[2]], [1])

    x = capability("dispatch_packed", "Packed", "dispatch", "przekazanie spakowanego zamówienia")
    y = condition("carrier_booked", "przewoźnik zamówiony")
    z = condition("tracking_enabled", "monitorowanie aktywne")
    t = condition("invoice_issued", "faktura wystawiona")
    w2 = condition("invoice_archived", "faktura zarchiwizowana")
    add(10, "Niezależna gałąź fakturowania", [assumption(1,"required",fact(x)),
        assumption(2,"inferred",rel("requires",x,y)), assumption(3,"inferred",rel("requires",y,z)),
        assumption(4,"required",fact(t)), assumption(5,"required",rel("requires",t,w2))],
        "audit_review_requested", fact(z,False), fact(t,False), [[1,2,3]], [[2],[3]], [4],
        [f"fact:{w2}:true"])
    layouts = {
        "S01": {"ship_ready":(.15,.8), "payment_confirmed":(.5,.8), "invoice_ready":(.85,.8)},
        "S02": {"capture_authorized":(.15,.8), "authorization_valid":(.5,.8), "risk_check_passed":(.85,.8)},
        "S03": {"reserve_paid":(.15,.8), "stock_available":(.5,.8), "stock_missing":(.85,.8)},
        "S04": {"restock_backorder":(.15,.8), "warehouse_ready":(.5,.8), "supplier_confirmed":(.85,.8)},
        "S05": {"milestone_Preparing":(.25,.8), "milestone_Packed":(.75,.8),
                "packing_reverse_requested":(.25,.48), "packing_started":(.75,.48)},
        "S06": {"milestone_Shipped":(.12,.86), "milestone_OutForDelivery":(.5,.62), "milestone_Delivered":(.88,.86),
                "delivery_reverse_requested":(.25,.40), "tracking_ready":(.75,.40)},
        "S07": {"cancel_preparing":(.5,.9), "payment_reversible":(.2,.65), "stock_releasable":(.8,.65), "cancellation_locked":(.5,.4)},
        "S08": {"return_delivered":(.5,.9), "return_window_open":(.2,.65), "receipt_valid":(.8,.65), "return_allowed":(.5,.4)},
        "S09": {"refund_returned":(.5,.94), "refund_authorized":(.5,.75), "funds_available":(.18,.55),
                "settlement_available":(.82,.55), "refund_hold":(.5,.35)},
        "S10": {"dispatch_packed":(.15,.84), "carrier_booked":(.5,.84), "tracking_enabled":(.85,.84),
                "invoice_issued":(.25,.45), "invoice_archived":(.75,.45)},
    }
    for scaffold in scaffolds:
        scaffold["layout"] = {key:list(point) for key,point in layouts[scaffold["id"]].items()}
    system = {"system":"orders", "schema_version":1,
              "description":"Jeden wspólny system; lokalne scaffoldy opisują osobne scenariusze polityk. Nie są łączone w globalną koniunkcję.",
              "vocabulary":{"states":STATES, "events":ACTIONS,
                  "guards":["payment_valid","payment_invalid","stock_available","stock_missing",
                            "within_window","outside_window","customer_present","customer_absent"],
                  "exclusive":[["payment_valid","payment_invalid"],["stock_available","stock_missing"],
                               ["within_window","outside_window"],["customer_present","customer_absent"]]},
              "initial":"Created", "model":{"states":STATES, "initial":"Created", "final":["Refunded"],
                  "transitions":[dict(zip(("from","event","guard","to"),t)) for t in TRANSITIONS]},
              "nodes":list(nodes.values())}
    return {"system":system,"scaffolds":scaffolds,"cases":cases,"gold":gold}


if __name__ == '__main__':
    target = Path(__file__).resolve().parent.parent / 'data' / 'orders_revision'
    target.mkdir(parents=True, exist_ok=True)
    for name, value in build().items():
        (target / f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Zapisano autorskie dane i jawne wzorce:', target)
