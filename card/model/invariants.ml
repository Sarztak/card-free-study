(* ============================================================================================================
   INVARIANTS (checks): what must hold after any run, or the engine is wrong. Each is an identity over the rows,
   statements and states, not a second copy of a rule. Each is trusted only once its test shows it passes on correct
   data AND fails on broken data (tests/test_card.ml).
   ============================================================================================================ *)

open Calendar
open Card

type invariant = Balance_adds_up | Borrowing_within_limit | Interest_part_within_balance | Rows_in_date_order
               | Statement_adds_up | Statement_matches_rows | Statements_follow_on | Due_21_days_after_statement
               | Interest_only_on_statement_days | Built_up_interest_not_negative

let says = function
  | Balance_adds_up -> "Balance = starting balance + purchases + interest - payments."
  | Borrowing_within_limit -> "No purchase leaves the balance above the limit (interest may)."
  | Interest_part_within_balance -> "Unpaid charged interest is between zero and the balance owed (zero when in credit)."
  | Rows_in_date_order -> "Rows are in date order."
  | Statement_adds_up -> "Each statement: closing = opening + purchases - payments + interest."
  | Statement_matches_rows -> "Each statement's purchases, payments and interest equal the rows dated in its period."
  | Statements_follow_on -> "Each statement opens with the last one's closing balance, the day after it closed."
  | Due_21_days_after_statement -> "Each due date is at least 21 days after its statement (12 CFR 1026.5(b)(2)(ii))."
  | Interest_only_on_statement_days -> "Interest rows appear only on statement days."
  | Built_up_interest_not_negative -> "Interest built up since the last statement is never below zero."

let check (t : terms) ~(start : state) ~(rows : row list) ~(states : state list) =
  let sum ?(inside = fun _ -> true) w = List.fold_left (fun a r -> if r.what = w && inside r.on_ then a + r.amount else a) 0 rows in
  let final = match List.rev states with s :: _ -> s | [] -> start in
  let sts = List.rev final.statements in
  let bad = ref [] in
  let fail i = if not (List.mem i !bad) then bad := i :: !bad in
  if final.balance <> start.balance + sum Borrowed + sum Interest - sum Paid then fail Balance_adds_up;
  List.iter (fun r -> if r.what = Borrowed && r.balance_after > t.Terms.limit then fail Borrowing_within_limit) rows;
  List.iter (fun s -> if s.unpaid_interest < 0 || s.unpaid_interest > max 0 s.balance then fail Interest_part_within_balance;
    if s.accrued < 0. then fail Built_up_interest_not_negative) (start :: states);
  let rec ordered = function a :: (b :: _ as tl) -> Date.compare a.on_ b.on_ <= 0 && ordered tl | _ -> true in
  if not (ordered rows) then fail Rows_in_date_order;
  List.iter (fun st ->
    if st.closing <> st.opening + st.purchases - st.payments + st.interest then fail Statement_adds_up;
    let inside d = Date.compare d st.from_ >= 0 && Date.compare d st.closed_on <= 0 in
    if st.purchases <> sum ~inside Borrowed || st.payments <> sum ~inside Paid || st.interest <> sum ~inside Interest then fail Statement_matches_rows;
    if days_between st.closed_on st.due < 21 then fail Due_21_days_after_statement) sts;
  let rec follow = function a :: (b :: _ as tl) -> b.opening = a.closing && Date.compare b.from_ (Date.next a.closed_on) = 0 && follow tl | _ -> true in
  if not (follow sts) || (match sts with f :: _ -> f.opening <> start.balance | [] -> false) then fail Statements_follow_on;
  List.iter (fun r -> if r.what = Interest && not (List.exists (fun st -> Date.compare st.closed_on r.on_ = 0) sts) then fail Interest_only_on_statement_days) rows;
  List.rev !bad
