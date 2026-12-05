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
  State.make t ~today:on_ ~balance ~unpaid_interest:0 ~accrued:0. ~period_from:on_ ~period_opening:balance
    ~period_purchases:0 ~period_payments:0 ~next_close:(next_close_after t on_) ~statements:[] ~interest_so_far:0 ~dues:[]

let row ~on_ ~what ~amount ~balance_after = must "row" (Row.make ~on_ ~what ~amount ~balance_after)

(* ---------- money ---------- *)
(* What can still be borrowed: the limit minus the balance; never below zero; a credit adds to it. *)
let available (t : terms) (s : state) = max 0 (t.Terms.limit - s.State.balance)

(* The most that can be paid: no limit, or up to the card's credit cap. *)
let payable (t : terms) (s : state) = match t.Terms.credit_cap with None -> None | Some c -> Some (max 0 (s.balance + c))

(* The daily rate: the yearly rate divided by the issuer's days in the year. *)
let daily_rate (t : terms) = t.Terms.rate /. 100. /. float_of_int (days_in_year t.Terms.day_basis)

(* The balance a day's interest is worked out on, in cents. With compounding: the balance plus the interest built up
   since the last statement. Without: the balance minus charged interest not yet paid. Never below zero: a credit earns
   no interest. *)
let interest_base (t : terms) (s : state) = Float.max 0. (match t.Terms.compounding with
  | Compounded_daily -> float_of_int s.State.balance +. s.State.accrued
  | Not_compounded -> float_of_int (s.State.balance - s.State.unpaid_interest))

(* ---------- minimum payment ---------- *)
(* Payments count toward what is due, oldest amount due first; fully paid amounts drop off. *)
let count_toward_dues (dues : due list) a =
  let rec go a = function
    | [] -> []
    | (d : due) :: tl -> if a >= d.left then go (a - d.left) tl
      else must "due" (Due.make ~statement_closed:d.statement_closed ~due_on:d.due_on ~left:(d.left - a)) :: tl in
  go a dues

(* What is past due on a day: what is left of amounts whose due date is before that day. *)
let past_due_on (s : state) (d : date) = List.fold_left (fun a (x : due) -> if Date.compare x.Due.due_on d < 0 then a + x.left else a) 0 s.State.dues

(* The new part of a statement's minimum: the larger of the floor and percent x base (+ this statement's interest),
   rounded, plus any amount over the limit if the card adds it. *)
let round_cents (r : rounding) (x : float) = match r with
  | Up_to_dollar -> 100 * int_of_float (Float.ceil (x /. 100. -. 1e-9))
  | Down_to_dollar -> 100 * int_of_float (Float.floor (x /. 100. +. 1e-9))
  | To_cent -> int_of_float (Float.round x)
let new_minimum (t : terms) ~closing ~interest =
  let m = t.Terms.minimum in
  let base = max 0 (match m.base with Whole_balance -> closing | Without_new_charges -> closing - interest) in
  let pct = round_cents m.rounding (m.percent /. 100. *. float_of_int base +. (if m.add_interest then float_of_int interest else 0.)) in
  max m.floor pct + (if m.add_over_limit then max 0 (closing - t.Terms.limit) else 0)

type refusal = Amount_not_above_zero | Over_available of money | Over_credit_cap of money

(* Borrow: allowed up to what is available. Interest may take the balance past the limit, borrowing may not. *)
let borrow (t : terms) (s : state) a =
  if a <= 0 then Error Amount_not_above_zero
  else if a > available t s then Error (Over_available (available t s))
  else let s' = must "state" (State.update t s ~balance:(s.State.balance + a) ~period_purchases:(s.State.period_purchases + a) ()) in
    Ok (s', row ~on_:s.State.today ~what:Borrowed ~amount:a ~balance_after:s'.State.balance)

(* Pay: any amount above zero; more than is owed leaves a credit (12 CFR 1026.11), up to the card's credit cap if it has
   one. The payment clears charged interest first (no rule sets this; DEFAULTS.md). Interest built up but not yet charged
   isn't in the balance, so paying the whole balance mid-period still leaves it to be charged on the statement. *)
let pay (t : terms) (s : state) a =
  if a <= 0 then Error Amount_not_above_zero
  else match payable t s with
    | Some most when a > most -> Error (Over_credit_cap most)
    | _ -> let s' = must "state" (State.update t s ~balance:(s.State.balance - a) ~unpaid_interest:(max 0 (s.State.unpaid_interest - a))
                                             ~period_payments:(s.State.period_payments + a) ~dues:(count_toward_dues s.State.dues a) ()) in
      Ok (s', row ~on_:s.State.today ~what:Paid ~amount:a ~balance_after:s'.State.balance)

let act (t : terms) (s : state) = function Borrow a -> borrow t s a | Pay a -> pay t s a

(* The interest charged on a statement: the built-up interest rounded to the nearest cent (Citi: "You authorize us to
   round interest charges to the nearest cent"); if any is charged, at least the card's minimum interest charge. *)
let interest_charge (t : terms) accrued =
  let c = int_of_float (Float.round accrued) in if c > 0 then max c t.Terms.minimum_interest else 0

(* End of the day: the day's interest is added to what has built up. On the statement day it is charged as one row
   (built up before a payment that left a credit, it is covered by the credit), the statement closes with its due date,
   and the next period starts. *)
let end_of_day (t : terms) (s : state) =
  let open State in
  let accrued = s.accrued +. interest_base t s *. daily_rate t in
  if Date.compare s.today s.next_close <> 0 then (must "state" (update t s ~accrued ~today:(Date.next s.today) ()), None, None)
  else
    let interest = interest_charge t accrued in
    let balance = s.balance + interest in
    let due_on = due_after_close t s.today in
    (* The minimum: past due + the new part, never more than the balance owed; the new part is also kept within what is owed
       beyond amounts already due (some may not be due yet). 0 when the statement closes at 0 or in credit. *)
    let past_due = past_due_on s (Date.next s.today) in
    let already = List.fold_left (fun a (x : due) -> a + x.Due.left) 0 s.dues in
    let fresh = if balance <= 0 then 0 else min (new_minimum t ~closing:balance ~interest) (max 0 (balance - already)) in
    let minimum = past_due + fresh in
    let dues = if fresh > 0 then s.dues @ [ must "due" (Due.make ~statement_closed:s.today ~due_on ~left:fresh) ] else s.dues in
    let st = must "statement" (Statement.make ~from_:s.period_from ~closed_on:s.today ~opening:s.period_opening
      ~purchases:s.period_purchases ~payments:s.period_payments ~interest ~closing:balance ~due:due_on ~past_due ~minimum) in
    let s' = must "state" (make t ~today:(Date.next s.today) ~balance ~unpaid_interest:(min (s.unpaid_interest + interest) (max 0 balance))
      ~accrued:0. ~period_from:(Date.next s.today) ~period_opening:balance ~period_purchases:0 ~period_payments:0
      ~next_close:(next_close_after t s.today) ~statements:(st :: s.statements) ~interest_so_far:(s.interest_so_far + interest) ~dues) in
    let r = if interest > 0 then Some (row ~on_:s.today ~what:Interest ~amount:interest ~balance_after:balance) else None in
    (s', r, Some st)

(* A whole day: the actions in order (a refused one changes nothing and is reported), then the end of the day. *)
let run_day (t : terms) (s : state) (actions : action list) =
  let s, rows, refused = List.fold_left (fun (s, rows, refused) a -> match act t s a with
    | Ok (s', r) -> (s', r :: rows, refused)
    | Error why -> (s, rows, (a, why) :: refused)) (s, [], []) actions in
  let s', interest, st = end_of_day t s in
  (s', List.rev (match interest with Some r -> r :: rows | None -> rows), List.rev refused, st)
