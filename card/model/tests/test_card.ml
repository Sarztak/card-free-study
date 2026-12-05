(* Tests for the card: makers, dates, each rule, hand-worked examples, invariants on good and broken data.
   Each check prints only when it fails; the last line counts passes and failures. Run: card/model/tests/run_tests.sh *)

open Calendar
open Card
open Rules

let passed = ref 0 and failed = ref 0
let check name ok = if ok then incr passed else (incr failed; Printf.printf "FAIL  %s\n" name)
let section s = Printf.printf "-- %s\n" s
let ok = function Ok x -> x | Error _ -> failwith "expected Ok"
let day n = Option.get (Day_of_month.day n)
let terms ?day_basis ?compounding ?statement_rule ?(due = 20) limit rate =
  ok (Terms.make ?day_basis ?compounding ?statement_rule ~limit ~rate ~due_day:(day due) ())
let jan1 = date 2026 1 1
let s0 ?(t = terms 100000 24.) b = open_card t ~on_:jan1 ~balance:b
let rec days t s n = if n = 0 then s else let s', _, _ = end_of_day t s in days t s' (n - 1)
let ds d = Date.to_string d
let r = 0.24 /. 360.

let () =
  section "makers";
  let t = terms 100000 24. in
  check "defaults: 360 days, compounded daily, statement 25 days before due"
    (t.Terms.day_basis = Days_360 && t.Terms.compounding = Compounded_daily && t.Terms.statement_rule = Days_before_due 25);
  check "limit 0 refused" (Terms.make ~limit:0 ~rate:24. ~due_day:(day 20) () = Error [ Limit_not_above_zero ]);
  check "negative rate refused" (Terms.make ~limit:100000 ~rate:(-1.) ~due_day:(day 20) () = Error [ Rate_below_zero ]);
  check "any rate above zero is fine (no cap)" (Result.is_ok (Terms.make ~limit:100000 ~rate:79.9 ~due_day:(day 20) ()));
  check "gap of 20 days refused" (Terms.make ~statement_rule:(Days_before_due 20) ~limit:1 ~rate:1. ~due_day:(day 20) () = Error [ Gap_under_21_days 20 ]);
  check "gap of 21 days allowed" (Result.is_ok (Terms.make ~statement_rule:(Days_before_due 21) ~limit:1 ~rate:1. ~due_day:(day 20) ()));
  check "fixed: statement 3rd, due 28th allowed" (Result.is_ok (Terms.make ~statement_rule:(Fixed_day (day 3)) ~limit:1 ~rate:1. ~due_day:(day 28) ()));
  check "fixed: statement 10th, due 28th refused (18 days every month)"
    (match Terms.make ~statement_rule:(Fixed_day (day 10)) ~limit:1 ~rate:1. ~due_day:(day 28) () with
     | Error ps -> List.length ps = 12 && List.mem (Due_under_21_days_after_statement { in_month = Jan; days = 18 }) ps | _ -> false);
  check "fixed: statement 28th, due 20th refused for February only (20 days)"
    (Terms.make ~statement_rule:(Fixed_day (day 28)) ~limit:1 ~rate:1. ~due_day:(day 20) ()
     = Error [ Due_under_21_days_after_statement { in_month = Feb; days = 20 } ]);
  check "due on the last day of the month allowed" (Result.is_ok (Terms.make ~limit:1 ~rate:1. ~due_day:Day_of_month.last_day ()));

  section "dates";
  let t21 = terms ~statement_rule:(Days_before_due 21) 100000 24. in
  let c1 = next_close_after t21 (date 2026 2 1) in
  let c2 = next_close_after t21 c1 in
  let c3 = next_close_after t21 c2 in
  check (Printf.sprintf "21 days before the 20th: Feb 27, Mar 30, Apr 29 (got %s %s %s)" (ds c1) (ds c2) (ds c3))
    (ds c1 = "2026-02-27" && ds c2 = "2026-03-30" && ds c3 = "2026-04-29");
  check "the due dates stay on the 20th" (List.for_all (fun c -> (due_after_close t21 c).Date.day = 20) [ c1; c2; c3 ]);
  check "leap year: 21 days before Mar 20, 2028 is Feb 28" (ds (next_close_after t21 (date 2028 2 1)) = "2028-02-28");
  let tf = terms ~statement_rule:(Fixed_day (day 3)) ~due:28 100000 24. in
  check "fixed: closes Jan 3, due Jan 28" (ds (next_close_after tf jan1) = "2026-01-03" && ds (due_after_close tf (date 2026 1 3)) = "2026-01-28");
  check "default: opened Jan 1, first statement Jan 26 (25 days before Feb 20)" (ds (s0 0).next_close = "2026-01-26");
  check "a statement on the opening day isn't the first statement"
    (ds (next_close_after t (date 2026 1 26)) = "2026-02-23");
  let tl = ok (Terms.make ~statement_rule:(Days_before_due 25) ~limit:100000 ~rate:24. ~due_day:Day_of_month.last_day ()) in
  check "due on the last day: Feb 28 due, statement Feb 3" (ds (next_close_after tl (date 2026 2 1)) = "2026-02-03" && ds (due_after_close tl (date 2026 2 3)) = "2026-02-28");

  section "interest charged at the statement (limit $1,000, 24 %, 360 days; borrow $500 on Jan 1; statement Jan 26)";
  let s = fst (ok (borrow t (s0 0) 50000)) in
  let before = days t s 25 in
  check "no interest row before the statement: balance still $500" (before.balance = 50000 && before.accrued > 0.);
  let after, row, st = end_of_day t before in
  let exact = 50000. *. ((1. +. r) ** 26. -. 1.) in
  check (Printf.sprintf "26 days compounded = %.4f cents, charged %d" exact after.balance) (after.balance = 50000 + int_of_float (Float.round exact));
  check "charged as one row on Jan 26" (match row with Some x -> x.what = Interest && ds x.on_ = "2026-01-26" && x.amount = 874 | None -> false);
  check "statement: Jan 1 - Jan 26, opening 0, purchases 500, interest 8.74, closing 508.74, due Feb 20"
    (match st with Some x -> ds x.from_ = "2026-01-01" && ds x.closed_on = "2026-01-26" && x.opening = 0 && x.purchases = 50000
       && x.payments = 0 && x.interest = 874 && x.closing = 50874 && ds x.due = "2026-02-20" | None -> false);
  check "next period starts Jan 27, built-up interest back to 0" (ds after.period_from = "2026-01-27" && after.accrued = 0. && ds after.next_close = "2026-02-23");
  let tn = terms ~compounding:Not_compounded 100000 24. in
  let n = days tn (fst (ok (borrow tn (s0 ~t:tn 0) 50000))) 26 in
  check "not compounded: 26 x 33.33 cents = 8.67" (n.balance = 50867);
  let t365 = terms ~day_basis:Days_365 100000 24. in
  check "365 days charges less" ((days t365 (fst (ok (borrow t365 (s0 ~t:t365 0) 50000))) 26).balance < after.balance);
  check "zero rate charges nothing" (let t0 = terms 100000 0. in (days t0 (fst (ok (borrow t0 (s0 ~t:t0 0) 50000))) 26).balance = 50000);

  section "paying the whole balance mid-period still leaves the period's interest to be charged";
  let paid = fst (ok (pay (days t s 9) 50000)) in
  check "balance 0 on Jan 10" (paid.balance = 0 && ds paid.today = "2026-01-10");
  let atst = days t paid 17 in
  let exp = 50000. *. ((1. +. r) ** 9. -. 1.) *. ((1. +. r) ** 17.) in
  check (Printf.sprintf "statement charges the 9 days' interest (%.2f cents, still compounding) -> balance %d" exp atst.balance)
    (atst.balance = int_of_float (Float.round exp) && atst.balance = 304);

  section "credit balance";
  check "paying more than owed leaves a credit" (match pay (s0 50000) 50001 with Ok (s, _) -> s.balance = -1 | _ -> false);
  check "a credit adds to what can be borrowed" (available t (s0 (-10000)) = 110000);
  check "a credit earns no interest" ((days t (s0 (-10000)) 60).balance = -10000);
  check "borrowing uses the credit first" (match borrow t (s0 (-10000)) 4000 with Ok (s, _) -> s.balance = -6000 | _ -> false);
  check "borrowing past limit + credit refused" (borrow t (s0 (-10000)) 110001 = Error (Over_available 110000));
  let cr = days t (fst (ok (pay (days t s 9) 60000))) 17 in
  check "interest built up before an overpayment (9 days, 3.01; none on the credit after) is covered by the credit" (cr.balance = -10000 + 301 && cr.unpaid_interest = 0);
  check "pay 0 refused" (pay (s0 50000) 0 = Error Amount_not_above_zero);

  section "interest can pass the limit, borrowing can't";
  let over = days t (fst (ok (borrow t (s0 0) 100000))) 60 in
  check "balance above the limit after two statements" (over.balance > 100000 && List.length over.statements = 2);
  check "borrowing refused" (borrow t over 1 = Error (Over_available 0));

  section "invariants";
  let script = [ [ Borrow 50000 ]; []; [ Pay 2000; Borrow 30000 ] ] @ List.init 30 (fun _ -> []) @ [ [ Pay 90000 ] ]
               @ List.init 20 (fun _ -> []) @ [ [ Borrow 5000 ] ] @ List.init 40 (fun _ -> []) in
  let run t start = List.fold_left (fun (s, rows, states) acts -> let s', r, _, _ = run_day t s acts in (s', rows @ r, states @ [ s' ]))
      (start, [], []) script in
  let st0 = s0 0 in
  let final, rows, states = run t st0 in
  check "three statements in the run" (List.length final.statements = 3);
  let found = Invariants.check t ~start:st0 ~rows ~states in
  List.iter (fun i -> print_endline ("  broken: " ^ Invariants.says i)) found;
  check "all hold on a normal run" (found = []);
  let fails i ~rows ~states = List.mem i (Invariants.check t ~start:st0 ~rows ~states) in
  let with_final f = List.rev (match List.rev states with s :: tl -> f s :: tl | [] -> []) in
  let bump_st f = with_final (fun s -> { s with statements = (match s.statements with x :: tl -> f x :: tl | [] -> []) }) in
  check "Balance_adds_up catches a wrong row" (fails Invariants.Balance_adds_up ~rows:(List.map (fun r -> if r.what = Paid then { r with amount = r.amount + 1 } else r) rows) ~states);
  check "Statement_adds_up catches a wrong closing" (fails Invariants.Statement_adds_up ~rows ~states:(bump_st (fun x -> { x with closing = x.closing + 1 })));
  check "Statement_matches_rows catches a missing purchase" (fails Invariants.Statement_matches_rows ~rows ~states:(bump_st (fun x -> { x with purchases = x.purchases + 1; closing = x.closing + 1 })));
  check "Statements_follow_on catches a gap" (fails Invariants.Statements_follow_on ~rows ~states:(bump_st (fun x -> { x with opening = x.opening + 1; closing = x.closing + 1 })));
  check "Due_21_days_after_statement catches a 20-day due date" (fails Invariants.Due_21_days_after_statement ~rows ~states:(bump_st (fun x -> { x with due = add_days x.closed_on 20 })));
  check "Interest_only_on_statement_days catches interest on another day"
    (fails Invariants.Interest_only_on_statement_days ~rows:(rows @ [ { on_ = date 2026 3 31; what = Interest; amount = 0; balance_after = final.balance } ]) ~states);
  check "Borrowing_within_limit catches a purchase past the limit"
    (List.mem Invariants.Borrowing_within_limit (Invariants.check t ~start:st0 ~rows:[ { on_ = jan1; what = Borrowed; amount = 100001; balance_after = 100001 } ] ~states:[]));
  check "Interest_part_within_balance catches unpaid interest on a credit"
    (List.mem Invariants.Interest_part_within_balance (Invariants.check t ~start:st0 ~rows:[] ~states:[ { (s0 (-100)) with unpaid_interest = 1 } ]));
  check "Built_up_interest_not_negative catches a negative build-up"
    (List.mem Invariants.Built_up_interest_not_negative (Invariants.check t ~start:st0 ~rows:[] ~states:[ { st0 with accrued = -1. } ]));
  check "Rows_in_date_order catches rows out of order" (fails Invariants.Rows_in_date_order ~rows:(List.rev rows) ~states);

  Printf.printf "%d passed, %d failed\n" !passed !failed;
  if !failed > 0 then exit 1
