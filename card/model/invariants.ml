(* ============================================================================================================
   INVARIANTS (second check): what must hold over a whole run. One value's own rules are in its maker (card.ml), so a
   bad statement or state can't exist; these check what one value alone can't show: values against each other and
   against the rows. Each is an identity, not a second copy of a rule, and is trusted only once its test shows it passes
   on correct data AND fails on broken data (tests/test_card.ml).
   ============================================================================================================ *)

open Calendar
open Card
open Card.Row
open Card.Statement
open Card.State

type invariant = Balance_adds_up | Borrowing_within_limit | Rows_in_date_order | Statement_matches_rows
               | Statements_follow_on | Interest_only_on_statement_days | Past_due_within_last_minimum
               | Late_fee_within_caps | Late_fee_only_after_a_missed_deadline

let says = function
  | Balance_adds_up -> "Balance = starting balance + purchases + interest + fees - payments."
  | Borrowing_within_limit -> "No purchase leaves the balance above the limit (interest may)."
  | Rows_in_date_order -> "Rows are in date order."
  | Statement_matches_rows -> "Each statement's purchases, payments, interest and fees equal the rows dated in its period."
  | Late_fee_within_caps -> "Each late fee is at most the safe harbor and at most the minimum of the statement whose deadline it follows."
  | Late_fee_only_after_a_missed_deadline -> "A late fee is charged only the day after a statement's deadline."
  | Statements_follow_on -> "The first statement opens with the starting balance; each next one opens with the last one's closing, the day after it closed."
  | Interest_only_on_statement_days -> "Interest rows appear only on statement days."
  | Past_due_within_last_minimum -> "A statement's past due is never more than the minimum before it (plus any earlier minimum not yet late then), less the payments made after that statement closed."

let check (t : terms) ~(start : state) ~(rows : row list) ~(final : state) =
  let sum ?(inside = fun _ -> true) w = List.fold_left (fun a (r : row) -> if r.what = w && inside r.on_ then a + r.amount else a) 0 rows in
  let sts = List.rev final.statements in
  let bad = ref [] in
  let fail i = if not (List.mem i !bad) then bad := i :: !bad in
  if final.balance <> start.balance + sum Borrowed + sum Interest + sum Late_fee + sum Annual_fee + sum Transaction_fee - sum Paid then fail Balance_adds_up;
  List.iter (fun (r : row) -> if r.what = Borrowed && r.balance_after > t.Terms.limit then fail Borrowing_within_limit) rows;
  let rec ordered = function (a : row) :: ((b : row) :: _ as tl) -> Date.compare a.on_ b.on_ <= 0 && ordered tl | _ -> true in
  if not (ordered rows) then fail Rows_in_date_order;
  List.iter (fun (st : statement) ->
    let inside d = Date.compare d st.from_ >= 0 && Date.compare d st.closed_on <= 0 in
    if st.purchases <> sum ~inside Borrowed || st.payments <> sum ~inside Paid || st.interest <> sum ~inside Interest
       || st.late_fees <> sum ~inside Late_fee || st.annual_fees <> sum ~inside Annual_fee
       || st.transaction_fees <> sum ~inside Transaction_fee then fail Statement_matches_rows) sts;
  List.iter (fun (r : row) -> if r.what = Late_fee then
    match List.find_opt (fun (st : statement) -> Date.compare (Date.next (next_business_day st.due)) r.on_ = 0) sts with
    | None -> fail Late_fee_only_after_a_missed_deadline
    | Some st -> if r.amount > safe_harbor_repeat || r.amount > st.minimum then fail Late_fee_within_caps) rows;
  let rec follow = function (a : statement) :: ((b : statement) :: _ as tl) -> b.opening = a.closing && Date.compare b.from_ (Date.next a.closed_on) = 0 && follow tl | _ -> true in
  if not (follow sts) || (match sts with f :: _ -> f.opening <> start.balance | [] -> false) then fail Statements_follow_on;
  (* An earlier statement whose deadline falls after [a] closed was not yet late on [a], so it is not in [a]'s minimum;
     its own new part can still become past due by [b] (a due date later than the next statement: long gaps, short months). *)
  let rec carried before = function
    | (a : statement) :: ((b : statement) :: _ as tl) ->
      let paid_after = sum ~inside:(fun d -> Date.compare d a.closed_on > 0 && Date.compare d b.closed_on <= 0) Paid in
      let not_yet_late = List.fold_left (fun x (c : statement) ->
          if Date.compare (next_business_day c.due) a.closed_on > 0 then x + c.minimum - c.past_due else x) 0 before in
      b.past_due <= max 0 (a.minimum + not_yet_late - paid_after) && carried (a :: before) tl
    | _ -> true in
  if not (carried [] sts) then fail Past_due_within_last_minimum;
  List.iter (fun (r : row) -> if r.what = Interest && not (List.exists (fun (st : statement) -> Date.compare st.closed_on r.on_ = 0) sts) then fail Interest_only_on_statement_days) rows;
  List.rev !bad
