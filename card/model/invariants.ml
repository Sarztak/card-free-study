(* ============================================================================================================
   INVARIANTS (checks): what must hold after any run, or the engine is wrong. Each is an identity over the rows and
   states, not a second copy of a rule (a copy would share the rule's mistakes). Each is trusted only once its test
   shows it passes on correct data AND fails on broken data (tests/test_card.ml).
   ============================================================================================================ *)

open Card

type invariant = Balance_adds_up | Never_below_zero | Borrowing_within_limit | Interest_part_within_balance
               | Carry_below_a_cent | Rows_in_day_order

let says = function
  | Balance_adds_up -> "Balance = starting balance + borrowed + interest - paid."
  | Never_below_zero -> "No row leaves the balance below zero."
  | Borrowing_within_limit -> "No borrowing leaves the balance above the limit (interest may)."
  | Interest_part_within_balance -> "Unpaid interest is between zero and the balance."
  | Carry_below_a_cent -> "Interest carried to the next day is at least zero and below one cent."
  | Rows_in_day_order -> "Rows are in day order."

let check (t : terms) ~(start : state) ~(rows : row list) ~(states : state list) =
  let sum w = List.fold_left (fun a r -> if r.what = w then a + r.amount else a) 0 rows in
  let final = match List.rev states with s :: _ -> s | [] -> start in
  let bad = ref [] in
  let fail i = if not (List.mem i !bad) then bad := i :: !bad in
  if final.balance <> start.balance + sum Borrowed + sum Interest - sum Paid then fail Balance_adds_up;
  List.iter (fun r -> if r.balance_after < 0 then fail Never_below_zero;
    if r.what = Borrowed && r.balance_after > t.Terms.limit then fail Borrowing_within_limit) rows;
  List.iter (fun s -> if s.unpaid_interest < 0 || s.unpaid_interest > s.balance then fail Interest_part_within_balance;
    if s.carry < 0. || s.carry >= 1. then fail Carry_below_a_cent) (start :: states);
  let rec ordered = function a :: (b :: _ as tl) -> a.on_day <= b.on_day && ordered tl | _ -> true in
  if not (ordered rows) then fail Rows_in_day_order;
  List.rev !bad
