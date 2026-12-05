(* ============================================================================================================
   RULES (layer 2): how things happen, one small function per rule, each tested on its own (tests/test_card.ml).
   A day runs in this order: the person's actions, in the order taken; then the day's interest is worked out; then,
   on a statement day, the period's interest is charged and the statement closes.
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

(* The first statement date after day d. Closes rise month by month, so the first later one is found going forward
   from d's month (no searching back and forth). *)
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
   shorter than a month (comment 2(a)(4)-3 exempts the first cycle from the equal-length rule). A negative starting
   balance is a credit already on the card. *)
let open_card (t : terms) ~(on_ : date) ~balance =
  { today = on_; balance; unpaid_interest = 0; accrued = 0.; period_from = on_; period_opening = balance;
    period_purchases = 0; period_payments = 0; next_close = next_close_after t on_; statements = []; interest_so_far = 0 }

(* ---------- money ---------- *)
(* What can still be borrowed: the limit minus the balance; never below zero; a credit adds to it. *)
let available (t : terms) (s : state) = max 0 (t.Terms.limit - s.balance)

(* The daily rate: the yearly rate divided by the issuer's days in the year. *)
let daily_rate (t : terms) = t.Terms.rate /. 100. /. float_of_int (days_in_year t.Terms.day_basis)

(* The balance a day's interest is worked out on, in cents. With compounding: the balance plus the interest built up
   since the last statement (the prior days' interest is in the daily balance). Without: the balance minus charged
   interest not yet paid, and not the interest built up. Never below zero: a credit earns no interest. *)
let interest_base (t : terms) (s : state) = Float.max 0. (match t.Terms.compounding with
  | Compounded_daily -> float_of_int s.balance +. s.accrued
  | Not_compounded -> float_of_int (s.balance - s.unpaid_interest))

type refusal = Amount_not_above_zero | Over_available of money

(* Borrow: allowed up to what is available. Interest may take the balance past the limit, borrowing may not. *)
let borrow (t : terms) (s : state) a =
  if a <= 0 then Error Amount_not_above_zero
  else if a > available t s then Error (Over_available (available t s))
  else let s' = { s with balance = s.balance + a; period_purchases = s.period_purchases + a } in
    Ok (s', { on_ = s.today; what = Borrowed; amount = a; balance_after = s'.balance })

(* Pay: any amount above zero; more than is owed leaves a credit (12 CFR 1026.11). The payment clears charged interest
   first (no rule sets this; DEFAULTS.md). Interest built up but not yet charged isn't in the balance, so it can't be paid
   yet: paying the whole balance mid-period still leaves that interest to be charged on the statement. *)
let pay (s : state) a =
  if a <= 0 then Error Amount_not_above_zero
  else let s' = { s with balance = s.balance - a; unpaid_interest = max 0 (s.unpaid_interest - a); period_payments = s.period_payments + a } in
    Ok (s', { on_ = s.today; what = Paid; amount = a; balance_after = s'.balance })

let act (t : terms) (s : state) = function Borrow a -> borrow t s a | Pay a -> pay s a

(* End of the day: the day's interest is added to what has built up. On the statement day the built-up interest is
   rounded to the cent and charged as one row (built up before a payment that left a credit, it is
   covered by the credit), the statement closes with its due date, and the next period starts. *)
let end_of_day (t : terms) (s : state) =
  let accrued = s.accrued +. interest_base t s *. daily_rate t in
  if Date.compare s.today s.next_close <> 0 then ({ s with accrued; today = Date.next s.today }, None, None)
  else
    let interest = int_of_float (Float.round accrued) in
    let balance = s.balance + interest in
    let st = { from_ = s.period_from; closed_on = s.today; opening = s.period_opening; purchases = s.period_purchases;
               payments = s.period_payments; interest; closing = balance; due = due_after_close t s.today } in
    (* Interest charged onto a credit is covered by the credit: only what is still owed counts as unpaid interest. *)
    let s' = { today = Date.next s.today; balance; unpaid_interest = min (s.unpaid_interest + interest) (max 0 balance); accrued = 0.;
               period_from = Date.next s.today; period_opening = balance; period_purchases = 0; period_payments = 0;
               next_close = next_close_after t s.today; statements = st :: s.statements;
               interest_so_far = s.interest_so_far + interest } in
    let row = if interest > 0 then Some { on_ = s.today; what = Interest; amount = interest; balance_after = balance } else None in
    (s', row, Some st)

(* A whole day: the actions in order (a refused one changes nothing and is reported), then the end of the day. *)
let run_day (t : terms) (s : state) (actions : action list) =
  let s, rows, refused = List.fold_left (fun (s, rows, refused) a -> match act t s a with
    | Ok (s', r) -> (s', r :: rows, refused)
    | Error why -> (s, rows, (a, why) :: refused)) (s, [], []) actions in
  let s', interest, st = end_of_day t s in
  (s', List.rev (match interest with Some r -> r :: rows | None -> rows), List.rev refused, st)
