(* ============================================================================================================
   RULES (layer 2): how things happen, one small function per rule, each tested on its own (tests/test_card.ml).
   A day runs in this order: the person's actions, in the order taken; then the day's interest is worked out; then,
   on a statement day, the period's interest is charged and the statement closes.
   Every value is built through its maker (card.ml); a refusal there is an engine bug and stops the run.
   ============================================================================================================ *)

open Calendar
open Card

(* ---------- dates ---------- *)
let due_in (t : terms) y m = Option.get (Date.make y m (day_in y m t.Terms.due_day))
let next_month (d : date) = let y, m = d.Date.year, d.Date.month in if m = Dec then (y + 1, Jan) else (y, month_of_number (month_number m + 1))

(* The statement closing in a given month's cycle: n days before that month's due date, or the fixed day. *)
let close_in (t : terms) y m = match t.Terms.statement_rule with
  | Days_before_due n -> add_days (due_in t y m) (-n)
  | Fixed_day d -> Option.get (Date.make y m (day_in y m d))

(* The first statement date after day d. Closes rise month by month, so it is found going forward from d's month. *)
let next_close_after (t : terms) (d : date) =
  let rec go y m = let c = close_in t y m in if Date.compare c d > 0 then c
    else let y', m' = next_month (Option.get (Date.make y m 1)) in go y' m' in
  go d.Date.year d.Date.month

(* The due date for a statement: n days later, or the first due day after the close. *)
let due_after_close (t : terms) (close : date) = match t.Terms.statement_rule with
  | Days_before_due n -> add_days close n
  | Fixed_day _ -> let rec go d = if d.Date.day = day_in d.Date.year d.Date.month t.Terms.due_day then d else go (Date.next d) in
    go (Date.next close)

(* Opening the card: the first statement period runs from the opening day to the first statement date, so it can be
   shorter than a month (comment 2(a)(4)-3 exempts the first cycle). A negative starting balance is a credit; the
   maker refuses one above the card's credit cap. *)
let open_card (t : terms) ~(on_ : date) ~balance =
  State.make t ~opened_on:on_ ~today:on_ ~balance ~unpaid_fees:0 ~unpaid_interest:0 ~accrued:0. ~period_from:on_ ~period_opening:balance
    ~period_purchases:0 ~period_payments:0 ~period_late_fees:0 ~period_annual_fees:0 ~period_transaction_fees:0 ~next_close:(next_close_after t on_)
    ~statements:[] ~interest_so_far:0 ~dues:[] ~pending:[] ~cycles:0 ~last_late_cycle:None ~stage:Normal ~charged_off:None
    ~paid_in_a_row:(if balance <= 0 then 2 else 0) ~in_grace:(balance <= 0) ~window:None
    ~parts:(List.mapi (fun i _ -> if i = 0 && balance > 0 then { empty_part with amount = balance } else empty_part) t.Terms.balances)

let row ?part ~on_ ~what ~amount ~balance_after () = must "row" (Row.make ?part ~on_ ~what ~amount ~balance_after ())
let state t (s : state) = State.update t s

(* ---------- balances (level 3) ---------- *)
let n_fixed (t : terms) = List.length t.Terms.balances
let lot_of (s : state) i = (List.nth s.State.parts i).lot
(* A balance's rules: the terms' own, or for a deferred purchase (level 4) D1, D2, ...: the plan's rate, penalty setting and
   percent in the minimum; no grace period while its plan runs (the card's after its end date, as an ordinary balance). *)
let rule (t : terms) (s : state) i =
  if i < n_fixed t then List.nth t.Terms.balances i
  else
    let l = Option.get (lot_of s i) in
    (* numbered within its kind: D1, D2, ... and P1, P2, ... *)
    let k = 1 + List.length (List.filter (fun (j, (p : part)) -> j >= n_fixed t && j < i && (match p.lot with Some m -> m.deferred = l.deferred && m.transfer = l.transfer | None -> false))
                               (List.mapi (fun j p -> (j, p)) s.State.parts)) in
    (* no grace period, during the plan or after it: after its end date the leftover is a carried balance, charged daily
       until paid (decided 8 Dec) *)
    if l.deferred then
      let d = List.nth t.Terms.deferred l.plan in
      { name = "D" ^ string_of_int k; rate = d.d_rate; grace = false; cap = None; fee = None; penalty = d.d_penalty; offer = None; min_percent = d.d_min_percent }
    else if l.transfer then
      let x = List.nth t.Terms.transfer_offer l.plan in
      { name = "T" ^ string_of_int k; rate = (if l.ended then x.t_after_rate else x.t_rate); grace = false; cap = None; fee = None; penalty = x.t_penalty;
        offer = None; min_percent = x.t_min_percent }
    else
      let p = List.nth t.Terms.promo l.plan in
      { name = "P" ^ string_of_int k; rate = (if l.ended then p.p_after_rate else p.p_rate); grace = false; cap = None; fee = None; penalty = p.p_penalty;
        offer = None; min_percent = p.p_min_percent }
(* A deferred balance whose plan is running and holding its interest. *)
(* Adds x to rate r's entry of a by-rate list (order of first use kept). *)
let bump l r x = if List.mem_assoc r l then List.map (fun (k, v) -> if k = r then (k, v +. x) else (k, v)) l else l @ [ (r, x) ]
let bump_days l r = if List.mem_assoc r l then List.map (fun (k, v) -> if k = r then (k, v + 1) else (k, v)) l else l @ [ (r, 1) ]
let join l m = List.fold_left (fun a (r, x) -> bump a r x) l m
let running (s : state) i = match lot_of s i with Some l -> l.deferred && l.holding && not l.ended | None -> false
let sum_parts f (ps : part list) = List.fold_left (fun a p -> a + f p) 0 ps
(* A state with new balance numbers: the card's totals (balance, unpaid fees and interest, built-up interest) follow from
   them; a credit (balance below zero) stays on the card. *)
let put (t : terms) (s : state) ?(credit = max 0 (- s.State.balance)) (parts : part list) =
  let owed = sum_parts (fun p -> p.amount) parts in
  must "state" (state t s ~parts ~balance:(if owed > 0 then owed else - credit) ~unpaid_fees:(sum_parts (fun p -> p.unpaid_fees) parts)
                  ~unpaid_interest:(sum_parts (fun p -> p.unpaid_interest) parts)
                  ~accrued:(List.fold_left (fun a p -> a +. p.accrued) 0. parts) ())
(* A credit is used up first by anything added to the card: returns what is left to add, and the credit left. *)
let use_credit credit amount = let c = min credit amount in (amount - c, credit - c)

(* ---------- money ---------- *)
(* What can still be borrowed: the limit minus the balance; never below zero; a credit adds to it. Into one balance: also
   no more than its cap allows (a credit is used first, so it adds to that too). *)
let available (t : terms) (s : state) = max 0 (t.Terms.limit - s.State.balance)
let available_in (t : terms) (s : state) i = match (rule t s i).cap with
  | None -> available t s
  | Some c -> min (available t s) (max 0 (c - (List.nth s.State.parts i).amount) + max 0 (- s.State.balance))

(* The most that can be paid: no limit, or up to the card's credit cap (payments waiting to count tomorrow included). *)
let payable (t : terms) (s : state) = match t.Terms.credit_cap with
  | None -> None | Some c -> Some (max 0 (s.State.balance - List.fold_left ( + ) 0 s.State.pending + c))

(* Whether a payment made at this time counts today: before the card's cut-off. At or after it, it counts tomorrow. *)
let counts_today (t : terms) (at : clock) = clock_minutes at < clock_minutes t.Terms.cutoff

(* The rate a balance has today: in the penalty stage, the penalty rate on every balance (Chase: "will apply to all existing
   balances on your account"; the terms refuse a penalty rate below any balance's rate); otherwise its own rate.
   rate_now: the first balance's. *)
let offer_rate (t : terms) (s : state) i = match (rule t s i).offer with
  | Some o when Date.compare s.State.today (add_months s.State.opened_on o.months) < 0 -> Some o.offer_rate
  | _ -> None
let rate_of (t : terms) (s : state) i = let b = rule t s i in match s.State.stage, t.Terms.penalty_rate with
  | Penalty _, Some p when b.penalty -> Float.max b.rate p          (* a penalty never lowers a rate; it replaces an offer while it lasts *)
  | _ -> (match offer_rate t s i with Some r -> r | None -> b.rate)
let rate_now (t : terms) (s : state) = rate_of t s 0

(* The daily rate: today's yearly rate divided by the issuer's days in the year. *)
let daily_rate_of (t : terms) (s : state) i = rate_of t s i /. 100. /. float_of_int (days_in_year t.Terms.day_basis)
let daily_rate (t : terms) (s : state) = daily_rate_of t s 0

(* The balance card fees go into (late fee, annual fee, the minimum interest top-up): always A, the purchase balance every
   card has; never a cash-advance, transfer or plan balance, whatever its rate (decided 8 Dec; Citi: late fee "to the regular
   purchase balance", other fees "generally" there too). Transaction fees follow their own balance's setting instead. *)
let fee_part (_ : terms) (_ : state) = 0

(* The balance a day's interest is worked out on, per balance, in cents. With compounding: its amount plus the interest
   built up on it since the last statement (fees in it earn interest too; Citi: the daily balance adds "interest accrued on
   the previous day's balance"). Without: the borrowed part only (unpaid fees and unpaid interest earn none). A credit on
   the card belongs to the account, not to a balance (1026.11), so it offsets no balance's daily interest; it pays charges
   as they post (decided 9 Dec). *)
let part_bases (t : terms) (s : state) =
  List.map (fun p -> match t.Terms.compounding with
    | Compounded_daily -> float_of_int p.amount +. p.accrued
    | Not_compounded -> float_of_int (max 0 (p.amount - p.unpaid_interest - p.unpaid_fees))) s.State.parts
let interest_base (t : terms) (s : state) = List.fold_left ( +. ) 0. (part_bases t s)

(* ---------- minimum payment ---------- *)
(* Payments count toward what is due, oldest amount due first; fully paid amounts drop off. *)
let count_toward_dues (dues : due list) a =
  let rec go a = function
    | [] -> []
    | (d : due) :: tl -> if a >= d.left then go (a - d.left) tl
      else must "due" (Due.make ~statement_closed:d.statement_closed ~due_on:d.due_on ~deadline:d.deadline ~left:(d.left - a)
                         ~statement_minimum:d.statement_minimum) :: tl in
  go a dues

(* The deadline for a due date: the due date, or the next business day when it isn't one (12 CFR 1026.10(d)). *)
let deadline_for (due_on : date) = next_business_day due_on

(* What is past due on a day: what is left of amounts whose deadline is before that day. *)
let past_due_on (s : state) (d : date) = List.fold_left (fun a (x : due) -> if Date.compare x.Due.deadline d < 0 then a + x.left else a) 0 s.State.dues

(* The new part of a statement's minimum: the larger of the floor and percent x base + this statement's interest and late
   fee, rounded, plus any amount over the limit if the card adds it. Other fees count through the percent. *)
let round_cents (x : float) = int_of_float (Float.round x)
(* bases: each balance's percent and its base (default: one, A's percent on the whole). The sum of percent x base, plus
   what is added, is rounded once; the floor and the amount over the limit apply to the total. *)
let new_minimum ?(late_fees = 0) ?bases (t : terms) ~closing ~interest =
  let m = t.Terms.minimum in
  let bases = match bases with Some b -> b | None ->
    [ (m.percent, max 0 (match m.base with Whole_balance -> closing | Without_new_charges -> closing - interest - late_fees)) ] in
  let added = interest + late_fees in
  let pct = round_cents (List.fold_left (fun a (p, b) -> a +. p /. 100. *. float_of_int b) 0. bases +. float_of_int added) in
  max m.floor pct + (if m.add_over_limit then max 0 (closing - t.Terms.limit) else 0)

type refusal = Amount_not_above_zero | Over_available of money | Over_credit_cap of money | Charged_off | No_such_balance | No_deferred_plan | No_promo_plan | No_transfer_offer

(* Borrow into balance i: allowed up to what is available there. Interest may take the balance past the limit, borrowing
   may not. A credit on the card is used first. *)
let borrow_in (t : terms) (s : state) i a =
  if i < 0 || i >= List.length t.Terms.balances then Error No_such_balance
  else if a <= 0 then Error Amount_not_above_zero
  else if a > available_in t s i then Error (Over_available (available_in t s i))
  else
    let added, credit = use_credit (max 0 (- s.State.balance)) a in
    let parts = List.mapi (fun j p -> if j = i then { p with amount = p.amount + added; purchases = p.purchases + a } else p) s.State.parts in
    let s' = put t s ~credit parts in
    let s' = must "state" (state t s' ~period_purchases:(s.State.period_purchases + a) ()) in
    let r = row ~part:i ~on_:s.State.today ~what:Borrowed ~amount:a ~balance_after:s'.State.balance () in
    (* its fee, if the balance has one: on top, into the same balance, a fee (may take the card over its limit) *)
    match (rule t s i).fee with
    | Some f when max f.flat (int_of_float (Float.round (f.percent_of /. 100. *. float_of_int a))) > 0 ->
      let fee = max f.flat (int_of_float (Float.round (f.percent_of /. 100. *. float_of_int a))) in
      let i = if f.into_first then 0 else i in
      let added, credit = use_credit (max 0 (- s'.State.balance)) fee in
      let parts = List.mapi (fun j p -> if j <> i then p else
          let amount = p.amount + added in { p with amount; unpaid_fees = min (p.unpaid_fees + fee) (amount - p.unpaid_interest) }) s'.State.parts in
      let s'' = put t s' ~credit parts in
      let s'' = must "state" (state t s'' ~period_transaction_fees:(s'.State.period_transaction_fees + fee) ()) in
      Ok (s'', [ r; row ~part:i ~on_:s.State.today ~what:Transaction_fee ~amount:fee ~balance_after:s''.State.balance () ])
    | _ -> Ok (s', [ r ])
let borrow (t : terms) (s : state) a = borrow_in t s 0 a   (* rows: the purchase, then its fee if any *)

(* The start of a deferred purchase's last two statement periods: the statement date before the period that holds the last
   due date on or before its end date, one period earlier (comment 53(b)-2: a period whose due date comes after the end
   doesn't count). The excess goes to it first from the day after. *)
let last_two_from (t : terms) ~ends_on ~(from_ : date) =
  let rec closes c acc = if Date.compare (due_after_close t c) ends_on > 0 then acc else closes (next_close_after t c) (c :: acc) in
  match closes (next_close_after t (add_days from_ (-70))) [] with
  | _ :: prev :: _ -> prev
  | _ -> add_days from_ (-1)
(* A purchase under the deferred plan: its own new balance (D1, D2, ...), ending the plan's months after today. Like any
   purchase it must fit what is available; a credit on the card is used first. While the penalty rate applies, its
   interest is charged, not held, until the penalty ends. *)
let borrow_deferred ?(plan = 0) (t : terms) (s : state) a = match List.nth_opt t.Terms.deferred plan with
  | None -> Error No_deferred_plan
  | Some d ->
    if a <= 0 then Error Amount_not_above_zero
    else if a > available t s then Error (Over_available (available t s))
    else
      let today = s.State.today in
      let ends_on = add_months today d.d_months in
      let lot = { deferred = true; transfer = false; plan; bought_on = today; ends_on; last_two_from = last_two_from t ~ends_on ~from_:today; built = 0.;
                  holding = (match s.State.stage with Penalty _ -> false | _ -> true); ended = false; built_at_close = 0.; subject_held = [] } in
      let added, credit = use_credit (max 0 (- s.State.balance)) a in
      let s' = put t s ~credit (s.State.parts @ [ { empty_part with amount = added; purchases = a; lot = Some lot } ]) in
      let s' = must "state" (state t s' ~period_purchases:(s.State.period_purchases + a) ()) in
      Ok (s', [ row ~part:(List.length s.State.parts) ~on_:today ~what:Borrowed ~amount:a ~balance_after:s'.State.balance () ])

(* A purchase under the promotional plan: its own new balance (P1, P2, ...) at the plan's rate until its end date. *)
let borrow_promo ?(plan = 0) (t : terms) (s : state) a = match List.nth_opt t.Terms.promo plan with
  | None -> Error No_promo_plan
  | Some p ->
    if a <= 0 then Error Amount_not_above_zero
    else if a > available t s then Error (Over_available (available t s))
    else
      let today = s.State.today in
      let ends_on = add_months today p.p_months in
      let lot = { deferred = false; transfer = false; plan; bought_on = today; ends_on; last_two_from = ends_on; built = 0.; holding = false; ended = false; built_at_close = 0.; subject_held = [] } in
      let added, credit = use_credit (max 0 (- s.State.balance)) a in
      let s' = put t s ~credit (s.State.parts @ [ { empty_part with amount = added; purchases = a; lot = Some lot } ]) in
      let s' = must "state" (state t s' ~period_purchases:(s.State.period_purchases + a) ()) in
      Ok (s', [ row ~part:(List.length s.State.parts) ~on_:today ~what:Borrowed ~amount:a ~balance_after:s'.State.balance () ])

(* A transfer under the transfer offer: its own new balance (T1, T2, ...) at the offer rate until its end date; it must fit
   what is available. Its fee goes on top, into the same balance (or A, if the offer says so), and may pass the limit. *)
let transfer_offer ?(plan = 0) (t : terms) (s : state) a = match List.nth_opt t.Terms.transfer_offer plan with
  | None -> Error No_transfer_offer
  | Some x ->
    if a <= 0 then Error Amount_not_above_zero
    else if a > available t s then Error (Over_available (available t s))
    else
      let today = s.State.today in
      (* No offer: the balance starts out as an offer balance does once its offer ends (ordinary, at the rate after). *)
      let ends_on, ended = match x.t_months with Some m -> add_months today m, false | None -> today, true in
      let lot = { deferred = false; transfer = true; plan; bought_on = today; ends_on; last_two_from = ends_on; built = 0.; holding = false; ended; built_at_close = 0.; subject_held = [] } in
      let i = List.length s.State.parts in
      let added, credit = use_credit (max 0 (- s.State.balance)) a in
      let s' = put t s ~credit (s.State.parts @ [ { empty_part with amount = added; purchases = a; lot = Some lot } ]) in
      let s' = must "state" (state t s' ~period_purchases:(s.State.period_purchases + a) ()) in
      let r = row ~part:i ~on_:today ~what:Borrowed ~amount:a ~balance_after:s'.State.balance () in
      let fee = max x.t_fee.flat (int_of_float (Float.round (x.t_fee.percent_of /. 100. *. float_of_int a))) in
      if fee <= 0 then Ok (s', [ r ])
      else
        let j = if x.t_fee.into_first then 0 else i in
        let added, credit = use_credit (max 0 (- s'.State.balance)) fee in
        let parts = List.mapi (fun k p -> if k <> j then p else
            let amount = p.amount + added in { p with amount; unpaid_fees = min (p.unpaid_fees + fee) (amount - p.unpaid_interest) }) s'.State.parts in
        let s'' = put t s' ~credit parts in
        let s'' = must "state" (state t s'' ~period_transaction_fees:(s'.State.period_transaction_fees + fee) ()) in
        Ok (s'', [ r; row ~part:j ~on_:today ~what:Transaction_fee ~amount:fee ~balance_after:s''.State.balance () ])

(* Where a payment goes across balances (12 CFR 1026.53; DEFAULTS.md). The part of it that meets what is still due of the
   minimum goes to the lowest rate first (the issuer's choice: Chase, Citi, Capital One); the rest to the highest rate first
   (the law). Rates and balances as on the day it is credited (comment 53-2). Equal rates share in proportion to what each
   owes (comment 53-4 allows any split), whole cents, a leftover cent to the first listed. What no balance takes is a credit. *)
let split (amounts : int array) (order : int list list) x =
  let give = Array.make (Array.length amounts) 0 in
  let x = List.fold_left (fun x group ->
      let room j = amounts.(j) - give.(j) in
      let total = List.fold_left (fun a j -> a + room j) 0 group in
      if x <= 0 || total = 0 then x
      else if x >= total then (List.iter (fun j -> give.(j) <- amounts.(j)) group; x - total)
      else begin
        let shares = List.map (fun j -> (j, x * room j / total)) group in
        List.iter (fun (j, sh) -> give.(j) <- give.(j) + sh) shares;
        let left = ref (x - List.fold_left (fun a (_, sh) -> a + sh) 0 shares) in
        List.iter (fun j -> if !left > 0 && room j > 0 then (let c = min !left (room j) in give.(j) <- give.(j) + c; left := !left - c)) group;
        0
      end) x order in
  (give, x)
(* A balance's end date, if it has one running: a deferred purchase's, or its offer's end. *)
let end_of (t : terms) (s : state) i = match lot_of s i, (rule t s i).offer with
  | Some l, _ -> if l.ended then None else Some l.ends_on
  | None, Some o -> let e = add_months s.State.opened_on o.months in if Date.compare s.State.today e < 0 then Some e else None
  | None, None -> None
(* Equal rates: one group shared in proportion, or (setting) split by end date, soonest first, no end date last. *)
let by_end (t : terms) (s : state) group = match t.Terms.equal_rates with
  | Share_in_proportion -> [ group ]
  | Soonest_end_first ->
    let ends = List.sort_uniq compare (List.filter_map (end_of t s) group) in
    List.filter (( <> ) []) (List.map (fun e -> List.filter (fun j -> end_of t s j = Some e) group) ends @ [ List.filter (fun j -> end_of t s j = None) group ])
(* How a balance ranks in the payment order. A running deferred balance: for the excess, 0 % (comment 53-4), except from the
   start of its last two statement periods to its end date, when it comes first (1026.53(b)(1)(i)); for the minimum part,
   0 % or its own rate (setting). Every other balance: its rate today. *)
let rank_excess (t : terms) (s : state) i = match lot_of s i with
  | Some l when running s i -> if Date.compare s.State.today l.last_two_from > 0 then infinity else 0.
  | _ -> rate_of t s i
let rank_min (t : terms) (s : state) i =
  if running s i then (match t.Terms.deferred_rank with Deferred_at_zero -> 0. | Deferred_at_its_rate -> rate_of t s i) else rate_of t s i
let rate_groups (t : terms) (s : state) ~lowest_first rank =
  let idx = List.init (List.length s.State.parts) Fun.id in
  let rates = List.sort_uniq compare (List.map rank idx) in
  let rates = if lowest_first then rates else List.rev rates in
  List.concat_map (fun r -> by_end t s (List.filter (fun j -> rank j = r) idx)) rates
let allocate (t : terms) (s : state) a =
  let amounts = Array.of_list (List.map (fun p -> p.amount) s.State.parts) in
  let due = List.fold_left (fun x (d : due) -> x + d.left) 0 s.State.dues in
  let to_min = min a due in
  let min_order = match t.Terms.minimum_to with
    | Lowest_rate_first -> rate_groups t s ~lowest_first:true (rank_min t s)
    | Highest_rate_first -> rate_groups t s ~lowest_first:false (rank_min t s)
    | In_proportion -> [ List.init (Array.length amounts) Fun.id ] in
  let high = rate_groups t s ~lowest_first:false (rank_excess t s) in
  let add a b = Array.mapi (fun j x -> x + b.(j)) a and less a b = Array.mapi (fun j x -> x - b.(j)) a in
  match t.Terms.judged_on with
  | Payment_day ->
    let g1, left1 = split amounts min_order to_min in
    let g2, left2 = split (less amounts g1) high (a - to_min + left1) in
    (add g1 g2, left2)
  | Statement_first ->
    (* the last statement's balances first (minimum, then the excess), then new transactions (highest rate first) *)
    let on_stmt = Array.of_list (List.map (fun p -> min p.on_stmt p.amount) s.State.parts) in
    let g1, left1 = split on_stmt min_order to_min in
    let g2, left2 = split (less on_stmt g1) high (a - to_min + left1) in
    let g12 = add g1 g2 in
    let g3, left3 = split (less amounts g12) high left2 in
    (add g12 g3, left3)

(* Posting a payment: the balance falls; it is split across balances (allocate), and inside each it clears fees, then
   interest, then borrowed money (DEFAULTS.md); it counts toward amounts due, oldest first. *)
let post (t : terms) (s : state) a =
  let given, extra = allocate t s a in
  let parts = List.mapi (fun j p ->
      let x = given.(j) in
      let f = min x p.unpaid_fees in
      let i = min (x - f) p.unpaid_interest in
      { p with amount = p.amount - x; unpaid_fees = p.unpaid_fees - f; unpaid_interest = p.unpaid_interest - i; paid = p.paid + x;
               on_stmt = max 0 (p.on_stmt - x) }) s.State.parts in
  let credit = max 0 (- s.State.balance) + extra in
  let window = Option.map (fun (w : window) -> { w with paid = w.paid + a }) s.State.window in
  (* what is due falls first (it never rises above what is owed), then the balances *)
  let s' = must "state" (state t s ~period_payments:(s.State.period_payments + a) ~dues:(count_toward_dues s.State.dues a) ~window ()) in
  let s' = put t s' ~credit parts in
  (s', row ~on_:s.State.today ~what:Paid ~amount:a ~balance_after:s'.State.balance ())

(* Pay: any amount above zero; more than is owed leaves a credit (12 CFR 1026.11), up to the card's credit cap if it has
   one. Made before the cut-off, it counts today; at or after it, it waits and counts tomorrow (no row until then). *)
let pay (t : terms) (s : state) ~(at : clock) a =
  if a <= 0 then Error Amount_not_above_zero
  else match payable t s with
    | Some most when a > most -> Error (Over_credit_cap most)
    | _ -> if counts_today t at then let s', r = post t s a in Ok (s', Some r)
      else Ok (must "state" (state t s ~pending:(s.State.pending @ [ a ]) ()), None)

let act (t : terms) (s : state) a = if s.State.charged_off <> None then Error Charged_off else match a with
  | Borrow a -> borrow t s a
  | Borrow_in (i, a) -> borrow_in t s i a
  | Pay (a, at) -> Result.map (fun (s, r) -> (s, Option.to_list r)) (pay t s ~at a)
  | Borrow_deferred a -> borrow_deferred t s a
  | Borrow_promo a -> borrow_promo t s a
  | Transfer_offer a -> transfer_offer t s a
  | Under_plan (Deferred_purchase, plan, a) -> borrow_deferred ~plan t s a
  | Under_plan (Promo_purchase, plan, a) -> borrow_promo ~plan t s a
  | Under_plan (Plan_transfer, plan, a) -> transfer_offer ~plan t s a

(* ---------- fees ---------- *)
(* Charging a fee: into the fee balance (fee_part), added to its unpaid fees (a fee charged onto a credit is covered by it). *)
let charge_fee (t : terms) (s : state) what amount =
  let i = fee_part t s in
  let added, credit = use_credit (max 0 (- s.State.balance)) amount in
  let parts = List.mapi (fun j p -> if j <> i then p else
      let amount' = p.amount + added in
      { p with amount = amount'; unpaid_fees = min (p.unpaid_fees + amount) (amount' - p.unpaid_interest); card_fees = p.card_fees + (if what = Late_fee then amount else 0) }) s.State.parts in
  let s' = put t s ~credit parts in
  let s' = must "state" (match what with
    | Late_fee -> state t s' ~period_late_fees:(s.State.period_late_fees + amount) ()
    | _ -> state t s' ~period_annual_fees:(s.State.period_annual_fees + amount) ()) in
  (s', row ~part:i ~on_:s.State.today ~what ~amount ~balance_after:s'.State.balance ())

(* The annual fee is charged on the opening day and each anniversary (Feb 29 openings: Feb 28 in other years). *)
let anniversary (opened : date) (d : date) =
  d.Date.month = opened.Date.month && d.Date.year >= opened.Date.year
  && (d.Date.day = opened.Date.day || (opened.Date.day = 29 && opened.Date.month = Feb && d.Date.day = 28 && days_in d.Date.year Feb = 28))

(* The late fee for missing a minimum: the first fee, or the repeat fee if a late fee was charged in this statement
   period or one of the six before it (12 CFR 1026.52(b)(1)(ii)(B)); never more than that statement's minimum
   (1026.52(b)(2)(i)(A)). *)
let late_fee_for (t : terms) (s : state) (d : due) =
  let repeat = match s.State.last_late_cycle with Some c -> s.State.cycles - c <= 6 | None -> false in
  min (if repeat then t.Terms.late_fee_repeat else t.Terms.late_fee_first) d.statement_minimum

(* The interest charged on a statement: the built-up interest rounded to the nearest cent (Citi: "You authorize us to
   round interest charges to the nearest cent"); if any is charged, at least the card's minimum interest charge. *)
(* Split across balances: worked out per balance, rounded once on the total (Citi: "we total all the daily interest
   amounts for all the daily balances and round to the nearest cent"). Each balance gets its whole cents; the cents still
   missing from the rounded total go one each to the balances with the largest dropped fractions; equal fractions: the
   higher rate on the statement day, then the larger interest (decided 9 Dec). *)
let split_interest (t : terms) (s : state) (exact : float list) =
  let total = int_of_float (Float.round (List.fold_left ( +. ) 0. exact)) in
  let floors = List.map (fun x -> int_of_float (Float.floor (x +. 1e-9))) exact in
  let missing = total - List.fold_left ( + ) 0 floors in
  let frac = List.mapi (fun i x -> (i, x -. float_of_int (List.nth floors i), x)) exact in
  let cmp (i, fi, xi) (j, fj, xj) =
    if Float.abs (fi -. fj) > 1e-9 then compare fj fi
    else let ri = rate_of t s i and rj = rate_of t s j in
      if ri <> rj then compare rj ri else if Float.abs (xi -. xj) > 1e-9 then compare xj xi else compare i j in
  let winners = List.filteri (fun k _ -> k < missing) (List.sort cmp frac) |> List.map (fun (i, _, _) -> i) in
  List.mapi (fun i c -> if List.mem i winners then c + 1 else c) floors
let interest_charge (t : terms) accrued =
  let c = int_of_float (Float.round accrued) in if c > 0 then max c t.Terms.minimum_interest else 0

(* ---------- the penalty rate ----------
   Checked as each new day starts, after late fees.
   Normal: a minimum still unpaid more than 60 days after its due date -> notice; the penalty starts 45 days later
     (12 CFR 1026.55(b)(4), 1026.9(g)).
   Notice given: on its day -> penalty; first review six months later.
   Penalty:
   - six-payment path (law, 1026.55(b)(4)(ii)): each statement minimum due on or after the day the penalty started counts
     when its deadline passes: paid in full -> +1, not -> the path closes. At six, the rate returns from the next statement
     period (comment 55(b)(4)-3: the issuer may wait until then).
   - review path (law sets the timing, 1026.59; the outcome rule is the engine's assumption): any amount due more than 60 days
     past its due date marks the period since the last review as not clean. On a review day: clean -> the rate returns 45
     days later (1026.59(a)(2)(i): within 45 days); not clean -> next review in six months.
   - on the return day: normal. *)
let update_stage (t : terms) (s : state) ~(ended : date) =
  let today = s.State.today in
  let over_60 = List.exists (fun (d : due) -> d.left > 0 && days_between d.due_on today > 60) s.State.dues in
  let earliest a b = match a with Some x when Date.compare x b <= 0 -> Some x | _ -> Some b in
  let stage = match s.State.stage with
    | Normal when t.Terms.penalty_rate <> None && over_60 -> Notice_given (add_days today 45)
    | Notice_given start when Date.compare start today <= 0 ->
      Penalty { since = start; on_time = 0; streak_alive = true; next_review = add_months start 6; clean = true; lower_on = None }
    | Penalty p ->
      (* Each statement due on or after the increase counts, including a $0 minimum (the required $0 was met on time:
         DEFAULTS.md). It is missed if anything required by its deadline (its minimum, which includes past due) is unpaid. *)
      let missed_now = List.exists (fun (d : due) -> Date.compare d.deadline ended <= 0 && d.left > 0) s.State.dues in
      let counted = List.exists (fun (st : statement) -> Date.compare (next_business_day st.due) ended = 0 && Date.compare st.due p.since >= 0) s.State.statements in
      let p = if counted && p.streak_alive then
          if missed_now then { p with streak_alive = false }
          else if p.on_time + 1 >= 6 then { p with on_time = 5; lower_on = earliest p.lower_on (Date.next s.State.next_close) }
          else { p with on_time = p.on_time + 1 }
        else p in
      let p = if over_60 then { p with clean = false } else p in
      let p = if Date.compare p.next_review today = 0 then
          { p with next_review = add_months p.next_review 6; clean = true;
                   lower_on = (if p.clean then earliest p.lower_on (match t.Terms.review_return with
                     | Next_statement_period -> Date.next s.State.next_close | Days_after_review n -> add_days today n) else p.lower_on) }
        else p in
      (match p.lower_on with Some d when Date.compare d today <= 0 -> Normal | _ -> Penalty p)
    | st -> st in
  (* Deferred purchases (comment 55(b)(1)-3.ii.C): when the penalty starts, the interest held so far is charged (on the next
     statement) and interest is charged from then; when it ends, interest is held again from that day. *)
  let lots f = put t s (List.map (fun p -> match p.lot with Some l when l.deferred && not l.ended -> f p l | _ -> p) s.State.parts) in
  let s = match s.State.stage, stage with
    | Notice_given _, Penalty _ -> lots (fun p l -> if l.holding then { p with accrued = p.accrued +. l.built; old_held = p.old_held +. l.built_at_close;
                                                                       subject = join p.subject l.subject_held;
                                                                       lot = Some { l with built = 0.; built_at_close = 0.; holding = false; subject_held = [] } } else p)
    | Penalty _, Normal -> lots (fun p l -> { p with lot = Some { l with holding = true } })
    | _ -> s in
  must "state" (state t s ~stage ())

(* ---------- the end of a day ----------
   1. The day's interest is added to what has built up.
   2. On the opening day or an anniversary, the annual fee is charged.
   3. On the statement day, the built-up interest is charged and the statement closes with its minimum and due date.
   4. The next day starts. For each amount due whose deadline was the day that ended and that is not fully paid, a late fee
      is charged (dated the new day). Payments made after yesterday's cut-off then count (they were late). *)
(* ---------- charge-off ----------
   Bank regulator policy (Uniform Retail Credit Classification and Account Management Policy, 2000): open-end credit
   "past due 180 cumulative days from the contractual due date" is charged off by the end of the month in which that
   happens. Days are counted from the due date (not the deadline) of the oldest amount still unpaid; payments count
   toward amounts due oldest first, so partial payments add up (one of the policy's two methods). The card ends there:
   the debt is still owed, but it is collected outside the card (DEFAULTS.md). *)
let charged_off_today (s : state) ~(ended : date) =
  let last_of_month = (Date.next ended).Date.month <> ended.Date.month in
  last_of_month && List.exists (fun (d : due) -> d.left > 0 && days_between d.due_on ended >= 180) s.State.dues

(* ---------- grace period (level 2) ----------
   The day's interest. Without a grace period: on the whole interest base, built up (level 1). With one:
   - between a statement's close and its deadline (the window): the part of the base that is the statement still unpaid
     (payments count toward it first, comment 54(a)(1)-5) builds up interest if that statement wasn't in grace, or is
     only tracked per dollar if it was; the rest (added since the close) builds up held interest, or plain interest if
     paying this statement can't bring the grace period back yet;
   - after the deadline: nothing in grace (the period's purchases are interest-free), everything out of grace. *)
let accrue (t : terms) (s : state) =
  let bases = part_bases t s in
  let parts = List.mapi (fun i (p, base) ->
      let r = daily_rate_of t s i and apr = rate_of t s i in
      match p.lot with
      | Some l when running s i ->
        (* a running deferred purchase: its interest is held, on its own amount only. Held interest is not owed and not on
           the balance, so it earns no interest itself, with or without compounding, and nothing builds at $0 (decided 9 Dec;
           Synchrony: interest "accrues ... from the purchase date" on the purchase). *)
        let b = float_of_int (max 0 (p.amount - p.unpaid_interest - p.unpaid_fees)) in
        { p with lot = Some { l with built = l.built +. b *. r; subject_held = bump l.subject_held apr b } }
      | _ ->
      let has_grace = (rule t s i).grace && t.Terms.grace <> No_grace_period in
      if not has_grace then { p with accrued = p.accrued +. base *. r; subject = bump p.subject apr base }
      else match s.State.window with
        | None -> if s.State.in_grace then p else { p with accrued = p.accrued +. base *. r; subject = bump p.subject apr base }
        | Some w ->
          let owed = max 0 (p.stmt - p.paid) in
          let owed = match t.Terms.compounding with
            | Compounded_daily -> owed
            | Not_compounded -> max 0 (owed - p.unpaid_interest - p.unpaid_fees) in   (* fees and interest earn none *)
          let held_base = match t.Terms.compounding with Compounded_daily -> p.held_new | Not_compounded -> 0. in
          let part = Float.min base (float_of_int owed) in
          let added = base -. part +. held_base in
          { p with accrued = p.accrued +. (if w.holds_statement then 0. else part *. r) +. (if w.holds_new then 0. else added *. r);
                   per_dollar = (if w.holds_statement then p.per_dollar +. (match t.Terms.compounding with
                     | Compounded_daily -> (1. +. p.per_dollar) *. r | Not_compounded -> r) else p.per_dollar);
                   held_new = (if w.holds_new then p.held_new +. added *. r else p.held_new);
                   subject = (let x = (if w.holds_statement then 0. else part) +. (if w.holds_new then 0. else added) in if x > 0. then bump p.subject apr x else p.subject);
                   stmt_days = (if w.holds_statement then bump_days p.stmt_days apr else p.stmt_days);
                   grace_held = (if w.holds_new && added > 0. then bump p.grace_held apr added else p.grace_held) })
      (List.combine s.State.parts bases) in
  put t s parts

(* On the deadline (after the day's payments; one made after the cut-off counts tomorrow, too late): the whole statement
   paid in full, the held interest is dropped, one more statement in a row; otherwise, for each balance with the grace
   period, it is kept, the statement's part recalculated on what is left unpaid of that balance, and the grace period is
   lost (for the card). *)
let clear_window p = { p with stmt = 0; paid = 0; per_dollar = 0.; held_new = 0.; grace_held = []; stmt_days = [] }
let settle (t : terms) (s : state) = match t.Terms.grace, s.State.window with
  | Grace_period regain, Some w when Date.compare w.deadline s.State.today = 0 ->
    if w.paid >= w.statement then
      let n = min 2 (s.State.paid_in_a_row + 1) in
      let s = put t s (List.map clear_window s.State.parts) in
      must "state" (state t s ~paid_in_a_row:n ~in_grace:(n >= regain) ~window:None ())
    else
      let parts = List.mapi (fun i p ->
          if not (rule t s i).grace then clear_window p else
          let left = p.stmt - p.paid in
          let left = match t.Terms.compounding with
            | Compounded_daily -> max 0 left | Not_compounded -> max 0 (left - p.unpaid_interest - p.unpaid_fees) in
          let kept = p.held_new +. (if w.holds_statement then float_of_int left *. p.per_dollar else 0.) in
          (* the held days now count as charged: what built held interest, and what is left of the statement on each held day *)
          let subject = join p.subject p.grace_held in
          let subject = if w.holds_statement then join subject (List.map (fun (r, n) -> (r, float_of_int (left * n))) p.stmt_days) else subject in
          clear_window { p with accrued = p.accrued +. kept; subject }) s.State.parts in
      let s = put t s parts in
      must "state" (state t s ~paid_in_a_row:0 ~in_grace:false ~window:None ())
  | _ -> s

(* A deferred purchase's end date (after the day's payments): paid to $0, the held interest is dropped; otherwise it is all
   charged, on the next statement (with daily compounding it builds interest from today, as if posted today). From then
   it is an ordinary balance at its plan's rate (d_rate; default A's). *)
let end_lots (t : terms) (s : state) =
  if List.exists (fun p -> match p.lot with Some l -> not l.ended && Date.compare l.ends_on s.State.today = 0 | None -> false) s.State.parts then
    put t s (List.map (fun p -> match p.lot with
      | Some l when not l.deferred && not l.ended && Date.compare l.ends_on s.State.today = 0 -> { p with lot = Some { l with ended = true } }
      | Some l when not l.ended && Date.compare l.ends_on s.State.today = 0 ->
        { p with accrued = p.accrued +. (if p.amount > 0 then l.built else 0.); old_held = p.old_held +. (if p.amount > 0 then l.built_at_close else 0.);
                 subject = (if p.amount > 0 then join p.subject l.subject_held else p.subject);
                 lot = Some { l with built = 0.; built_at_close = 0.; holding = false; ended = true; subject_held = [] } }
      | _ -> p) s.State.parts)
  else s

(* At a statement's close: its window opens. *)
let open_window (t : terms) (s : state) ~closing ~deadline = match t.Terms.grace with
  | No_grace_period -> None
  | Grace_period regain -> Some { statement = closing; deadline; paid = 0; holds_statement = s.State.in_grace;
                                  holds_new = s.State.paid_in_a_row + 1 >= regain }

let end_of_day (t : terms) (s : state) =
  if s.State.charged_off <> None then (s, [], None) else
  let s = accrue t s in
  let s = settle t s in
  let s = end_lots t s in
  let s, fee_rows = if t.Terms.annual_fee > 0 && anniversary s.State.opened_on s.State.today
    then let s, r = charge_fee t s Annual_fee t.Terms.annual_fee in (s, [ r ]) else (s, []) in
  let s, rows, st =
    if Date.compare s.State.today s.State.next_close <> 0 then (s, fee_rows, None)
    else
      (* Each balance's built-up interest is rounded and charged to it, as its own row; if any is charged, the card's
         minimum interest charge tops up the total, in the fee balance. A credit on the card covers interest first. *)
      let charges = split_interest t s (List.map (fun (p : part) -> p.accrued) s.State.parts) in
      let total = List.fold_left ( + ) 0 charges in
      let fp = fee_part t s in
      let charges = if total > 0 && total < t.Terms.minimum_interest
        then List.mapi (fun j c -> if j = fp then c + t.Terms.minimum_interest - total else c) charges else charges in
      (* A credit on the card pays these charges as they post, shared like a payment: highest rate first, by each
         balance's rate on the statement day (the rate the interest will carry from now on; comment 53-2 ranks payments by
         the rates on the day), equal rates by the equal-rates setting (decided 9 Dec; Citi: "We'll choose how to apply
         the credit"). *)
      let covered, left = split (Array.of_list charges) (rate_groups t s ~lowest_first:false (rate_of t s)) (max 0 (- s.State.balance)) in
      let credit = ref left in
      let running = ref s.State.balance in
      let parts, interest_rows = List.split (List.mapi (fun j ((p : part), c) ->
          let added = c - covered.(j) in
          running := !running + c;
          let amount = p.amount + added in
          ({ p with amount; unpaid_interest = min (p.unpaid_interest + added) (amount - p.unpaid_fees) },
           if c > 0 then [ row ~part:j ~on_:s.State.today ~what:Interest ~amount:c ~balance_after:!running () ] else []))
          (List.combine s.State.parts charges)) in
      let interest = List.fold_left ( + ) 0 charges in
      let open State in
      let balance = s.balance + interest in
      let due_on = due_after_close t s.today in
      (* The minimum: past due + the new part, never more than the balance owed; the new part is also kept within what is
         owed beyond amounts already due (some may not be due yet). 0 when the statement closes at 0 or in credit. *)
      let past_due = past_due_on s (Date.next s.today) in
      let already = List.fold_left (fun a (x : due) -> a + x.Due.left) 0 s.dues in
      (* Held interest from earlier periods, posted now, counts as balance, not as this statement's interest (our reading of
         "plus the interest charged on this statement"; Citi subtracts it the same way). *)
      let olds = List.map2 (fun (p : part) c -> min c (int_of_float (Float.round p.old_held))) s.parts charges in
      (* Only what is still unpaid comes out of the base and is added in full (decided 9 Dec): this statement's interest less any
         a credit paid, and this period's late fee less any a payment already cleared (fees clear first, older ones first). *)
      let fresh_interest = List.mapi (fun j c -> max 0 (c - List.nth olds j - covered.(j))) charges in
      let late_left = List.map (fun (p : part) -> min p.card_fees p.unpaid_fees) parts in
      let base_of j (p : part) c = max 0 (match t.Terms.minimum.base with Whole_balance -> p.amount | Without_new_charges -> p.amount - c - List.nth late_left j) in
      let in_plan (p : part) = match p.lot with Some l -> not l.ended | None -> false in
      let m = t.Terms.minimum in
      let fresh = if balance <= 0 then 0
        else
          let items = List.mapi (fun j ((p : part), c) -> (p, ((rule t s j).min_percent, base_of j p c), c)) (List.combine parts fresh_interest) in
          let split_floor = t.Terms.floor_ordinary_only && List.exists (fun (p, _, _) -> in_plan p) items in
          if not split_floor then
            min (new_minimum t ~bases:(List.map (fun (_, b, _) -> b) items) ~closing:balance ~interest:(List.fold_left ( + ) 0 fresh_interest)
                   ~late_fees:(List.fold_left ( + ) 0 late_left)) (max 0 (balance - already))
          else
            (* the floor on the ordinary balances only (below it, all they owe); each plan balance's share on top; worked out
               exactly and rounded once, on the total (decided 9 Dec; was: each part rounded on its own) *)
            let ord = List.filter (fun (p, _, _) -> not (in_plan p)) items and dfr = List.filter (fun (p, _, _) -> in_plan p) items in
            let owed_ord = List.fold_left (fun a ((p : part), _, _) -> a + p.amount) 0 ord in
            let int_ord = List.fold_left (fun a (_, _, c) -> a + c) 0 ord and int_dfr = List.fold_left (fun a (_, _, c) -> a + c) 0 dfr in
            let added = int_ord + List.fold_left ( + ) 0 (List.filteri (fun j _ -> not (in_plan (List.nth parts j))) late_left) in
            let pct = List.fold_left (fun a (_, (p, b), _) -> a +. p /. 100. *. float_of_int b) 0. ord +. float_of_int added in
            let ord_min = Float.min (Float.max (float_of_int m.floor) pct) (float_of_int owed_ord) in
            let dfr_min = List.fold_left (fun a (_, (p, b), _) -> a +. p /. 100. *. float_of_int b) 0. dfr +. float_of_int int_dfr in
            min (round_cents (ord_min +. dfr_min) + (if m.add_over_limit then max 0 (balance - t.Terms.limit) else 0)) (max 0 (balance - already)) in
      let minimum = past_due + fresh in
      let days = days_between s.period_from s.today + 1 in
      (* earlier statements closed in this calendar year (1026.7(b)(6): totals for the calendar year to date) *)
      let this_year f = List.fold_left (fun a (st : statement) -> if st.closed_on.Date.year = s.today.Date.year then a + f st else a) 0 s.State.statements in
      let dues = if fresh > 0 then s.dues @ [ must "due" (Due.make ~statement_closed:s.today ~due_on ~deadline:(deadline_for due_on) ~left:fresh ~statement_minimum:minimum) ] else s.dues in
      let st = must "statement" (Statement.make ~from_:s.period_from ~closed_on:s.today ~opening:s.period_opening
        ~purchases:s.period_purchases ~payments:s.period_payments ~interest ~late_fees:s.period_late_fees
        ~annual_fees:s.period_annual_fees ~transaction_fees:s.period_transaction_fees ~closing:balance ~due:due_on ~past_due ~minimum
        ~interest_year:(interest + this_year (fun st -> st.interest))
        ~fees_year:(s.period_late_fees + s.period_annual_fees + s.period_transaction_fees + this_year (fun st -> st.late_fees + st.annual_fees + st.transaction_fees))
        ~parts:(List.mapi (fun j ((p : part), c) -> { part_purchases = p.purchases; part_interest = c; part_closing = p.amount;
          part_pay_by = (match p.lot with Some l when l.deferred && not l.ended -> Some l.ends_on | _ -> None);
          part_rate = rate_of t s j;
          part_subject = List.filter_map (fun (r, x) -> let a = round_cents (x /. float_of_int days) in if a > 0 then Some (r, a) else None) p.subject }) (List.combine parts charges))) in
      (* The amount to pay in full for the grace period: the whole statement, or (setting) less each plan balance whose end
         date is not before the due date, plus its own share of the minimum (percent of its base, plus this period's interest
         on it), the shares worked out exactly and rounded once, to the cent. Never less than the minimum: paying it must
         never leave the minimum unpaid (decided 9 Dec). *)
      let to_pay = match t.Terms.plans_left_out_of_grace with
        | true ->
          let outs = List.mapi (fun j ((p : part), c) -> match p.lot with
              | Some l when not l.ended && Date.compare l.ends_on due_on >= 0 ->
                (p.amount, Float.min (float_of_int p.amount) ((rule t s j).min_percent /. 100. *. float_of_int (base_of j p c) +. float_of_int c))
              | _ -> (0, 0.)) (List.combine parts fresh_interest) in
          let owed = List.fold_left (fun a (x, _) -> a + x) 0 outs and shares = List.fold_left (fun a (_, y) -> a +. y) 0. outs in
          max (min minimum balance) (max 0 (balance - owed + round_cents shares))
        | false -> balance in
      let window = open_window t s ~closing:to_pay ~deadline:(deadline_for due_on) in
      let parts = List.map (fun (p : part) -> { (clear_window p) with accrued = 0.; purchases = 0; on_stmt = p.amount; card_fees = 0; old_held = 0.; subject = [];
                                                lot = Option.map (fun l -> { l with built_at_close = l.built; subject_held = [] }) p.lot;
                                                stmt = (if window = None then 0 else p.amount) }) parts in
      let s' = put t s ~credit:!credit parts in
      let s' = must "state" (state t s' ~period_from:(Date.next s.today) ~period_opening:balance ~period_purchases:0 ~period_payments:0
        ~period_late_fees:0 ~period_annual_fees:0 ~period_transaction_fees:0 ~next_close:(next_close_after t s.today) ~statements:(st :: s.statements)
        ~interest_so_far:(s.interest_so_far + interest) ~dues ~cycles:(s.cycles + 1) ~window ()) in
      (s', fee_rows @ List.concat interest_rows, Some st) in
  let ended = s.State.today and pending = s.State.pending in
  let s = must "state" (state t s ~today:(Date.next ended) ~pending:[] ()) in
  let s, late_rows = List.fold_left (fun (s, acc) (d : due) ->
      if Date.compare d.deadline ended = 0 && d.left > 0 then
        let amount = late_fee_for t s d in
        if amount > 0 then
          let s, r = charge_fee t s Late_fee amount in
          (must "state" (state t s ~last_late_cycle:(Some s.State.cycles) ()), acc @ [ r ])
        else (s, acc)
      else (s, acc)) (s, []) s.State.dues in
  let s = update_stage t s ~ended in
  let off = charged_off_today s ~ended in                    (* payments made after the cut-off on the last day come too late *)
  let s, posted = List.fold_left (fun (s, acc) a -> let s', r = post t s a in (s', acc @ [ r ])) (s, []) pending in
  let s = if off then must "state" (state t s ~charged_off:(Some ended) ()) else s in
  (s, rows @ late_rows @ posted, st)

(* A whole day: the actions in order (a refused one changes nothing and is reported), then the end of the day. *)
let run_day (t : terms) (s : state) (actions : action list) =
  let s, rows, refused = List.fold_left (fun (s, rows, refused) a -> match act t s a with
    | Ok (s', rs) -> (s', List.rev_append rs rows, refused)
    | Error why -> (s, rows, (a, why) :: refused)) (s, [], []) actions in
  let s', later, st = end_of_day t s in
  (s', List.rev rows @ later, List.rev refused, st)

(* ---------- repayment disclosures (12 CFR 1026.7(b)(12); Appendix M1) ----------
   Worked out by running the card forward from a statement's close under its own terms (decided 9 Dec, DEFAULTS.md): no new
   purchases or transfers; on each statement's due date, at noon, one payment (the minimum due, or a fixed amount but never
   less than the minimum due, never more than the balance), until a statement closes owing nothing. Annual fees, deferred
   end dates and the penalty's rules all apply as they would. *)
type payoff = Paid_off of int * money   (* the number of payments, and all that was paid *)
            | Never                     (* for 12 payments in a row the balance did not fall from one payment to the next (a
                                           one-off rise, such as held interest or an annual fee charged, doesn't count); or
                                           not paid off within 100 years; or the limit was passed *)

let pay_off (t : terms) (s : state) ~fixed ~limit =
  let last_day = add_days s.State.today (100 * 366) in
  let rec go s n total hist stuck =
    if Date.compare s.State.today last_day > 0 || n > limit then Never else
    let due_today = match s.State.statements with x :: _ -> Date.compare x.due s.State.today = 0 | [] -> false in
    let owed = List.fold_left (fun a (d : due) -> a + d.left) 0 s.State.dues in
    let amount = if due_today && s.State.balance > 0 then min s.State.balance (max fixed owed) else 0 in
    let s, n, total, hist, stuck = if amount > 0 then
        let up s' hist = match hist with b :: _ -> s'.State.balance >= b | [] -> false in
        (match pay t s ~at:noon amount with Ok (s', _) -> (s', n + 1, total + amount, s'.State.balance :: hist, if up s' hist then stuck + 1 else 0) | Error _ -> (s, n, total, hist, stuck))
      else (s, n, total, hist, stuck) in
    if stuck >= 12 then Never else
    let s', _, _, st = run_day t s [] in
    match st with
    | Some x when x.closing <= 0 -> Paid_off (n, total)
    | _ -> go s' n total hist stuck in
  go s 0 0 [] 0

(* What the statement's box shows. months None: never paid off by the minimum. three: the 3-year payment and its total,
   when shown. *)
type repayment = { months : int option; total : money; three : (money * money) option }

(* The estimate as shown: months under 2 years, otherwise years rounded to the nearest whole year (1026.7(b)(12)(i)(B)). *)
let shown_years months = (months + 6) / 12

(* s: the state just after a statement closed. None: no box (1026.7(b)(12)(v)): nothing owed; the minimum pays the whole
   balance; or the two periods before were each paid in full (payments at least the balance they started with) or owed
   nothing. *)
let repayment (t : terms) (s : state) = match s.State.statements with
  | [] -> None
  | x :: prev ->
    let paid_in_full (y : statement) = y.payments >= y.opening in
    let exempt = x.closing <= 0 || x.minimum >= x.closing
                 || (match prev with a :: b :: _ -> paid_in_full a && paid_in_full b | _ -> false) in
    if exempt then None else
    let mins = pay_off t s ~fixed:0 ~limit:max_int in
    (* the smallest fixed payment, to the cent, that clears the balance within 36 payments (M1(d)) *)
    let rec search lo hi = if lo >= hi then lo else
        let mid = (lo + hi) / 2 in
        match pay_off t s ~fixed:mid ~limit:36 with Paid_off _ -> search lo mid | Never -> search (mid + 1) hi in
    let three_year () =
      let p = search 1 (2 * x.closing) in
      match pay_off t s ~fixed:p ~limit:36 with Paid_off (_, tot) -> Some (p, tot) | Never -> None in
    match mins with
    | Never -> Some { months = None; total = 0; three = three_year () }
    | Paid_off (n, tot) ->
      (* the 3-year row only when the minimum takes more than 3 years, as shown, and that payment is not below this minimum *)
      let three = if n >= 24 && shown_years n > 3 then
          (match three_year () with Some (p, tot3) when p >= x.minimum -> Some (p, tot3) | _ -> None) else None in
      Some { months = Some n; total = tot; three }
