(* Tests for the card: makers, dates, each rule, hand-worked examples, invariants on good and broken data.
   Each check prints only when it fails; the last line counts passes and failures. Run: card/model/tests/run_tests.sh *)

open Calendar
open Card
open Card.Terms
open Card.Statement
open Card.State
open Card.Row
open Rules

let passed = ref 0 and failed = ref 0
let check name ok = if ok then incr passed else (incr failed; Printf.printf "FAIL  %s\n" name)
let section s = Printf.printf "-- %s\n" s
let ok = function Ok x -> x | Error _ -> failwith "expected Ok"
let day n = Option.get (Day_of_month.day n)
(* Level 0-1 tests run without a grace period (interest from the day of purchase); level 2 has its own section. *)
let terms ?day_basis ?compounding ?statement_rule ?(grace = No_grace_period) ?(due = 20) limit rate =
  ok (Terms.make ?day_basis ?compounding ?statement_rule ~grace ~limit ~rate ~due_day:(day due) ())
let jan1 = date 2026 1 1
let s0 ?(t = terms 100000 24.) b = ok (open_card t ~on_:jan1 ~balance:b)
let rec days t s n = if n = 0 then s else let s', _, _ = end_of_day t s in days t s' (n - 1)
let ds d = Date.to_string d
let r = 0.24 /. 360.

let () =
  section "makers";
  let t = terms 100000 24. in
  check "defaults: 360 days, compounded daily, statement 25 days before due"
    (t.day_basis = Days_360 && t.compounding = Compounded_daily && t.statement_rule = Days_before_due 25);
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
  let after, rows1, st = end_of_day t before in
  let exact = 50000. *. ((1. +. r) ** 26. -. 1.) in
  check (Printf.sprintf "26 days compounded = %.4f cents, charged %d" exact after.balance) (after.balance = 50000 + int_of_float (Float.round exact));
  check "charged as one row on Jan 26" (match rows1 with [ x ] -> x.what = Interest && ds x.on_ = "2026-01-26" && x.amount = 874 | _ -> false);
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
  let paid = fst (ok (pay t ~at:noon (days t s 9) 50000)) in
  check "balance 0 on Jan 10" (paid.balance = 0 && ds paid.today = "2026-01-10");
  let atst = days t paid 17 in
  let exp = 50000. *. ((1. +. r) ** 9. -. 1.) *. ((1. +. r) ** 17.) in
  check (Printf.sprintf "statement charges the 9 days' interest (%.2f cents, still compounding) -> balance %d" exp atst.balance)
    (atst.balance = int_of_float (Float.round exp) && atst.balance = 304);

  section "credit balance";
  check "paying more than owed leaves a credit" (match pay t ~at:noon (s0 50000) 50001 with Ok (s, _) -> s.balance = -1 | _ -> false);
  check "a credit adds to what can be borrowed" (available t (s0 (-10000)) = 110000);
  check "a credit earns no interest" ((days t (s0 (-10000)) 60).balance = -10000);
  check "borrowing uses the credit first" (match borrow t (s0 (-10000)) 4000 with Ok (s, _) -> s.balance = -6000 | _ -> false);
  check "borrowing past limit + credit refused" (borrow t (s0 (-10000)) 110001 = Error (Over_available 110000));
  let cr = days t (fst (ok (pay t ~at:noon (days t s 9) 60000))) 17 in
  check "interest built up before an overpayment (9 days, $3.01) keeps compounding until the statement (the credit offsets no balance), then the credit pays it"
    (cr.balance > -10000 + 301 && cr.balance <= -10000 + 306 && cr.unpaid_interest = 0);
  let tb2 = ok (Terms.make ~grace:No_grace_period ~more_balances:[ { min_percent = 1.; name = "B"; rate = 30.; grace = false; cap = None; fee = None; penalty = true; offer = None } ] ~limit:200000 ~rate:20. ~due_day:(day 20) ()) in
  let c1 = fst (ok (borrow_in tb2 (fst (ok (borrow tb2 (ok (open_card tb2 ~on_:jan1 ~balance:0)) 50000))) 1 50000)) in
  let c2 = days tb2 c1 10 in
  let c3 = fst (ok (pay tb2 ~at:noon c2 (c2.balance + 500))) in
  let c4 = days tb2 c3 16 in
  check "a $5 credit pays the statement's interest highest rate first: B (30 %) all, then part of A (20 %)"
    (List.length c4.statements = 1 && (List.nth c4.parts 1).amount = 0 && (List.nth c4.parts 0).amount > 0 && c4.balance > 0);
  check "pay 0 refused" (pay t ~at:noon (s0 50000) 0 = Error Amount_not_above_zero);

  section "interest can pass the limit, borrowing can't";
  let over = days t (fst (ok (borrow t (s0 0) 100000))) 60 in
  check "balance above the limit after two statements" (over.balance > 100000 && List.length over.statements = 2);
  check "borrowing refused" (borrow t over 1 = Error (Over_available 0));

  section "makers of statement, state and row";
  let mk ?(from_ = jan1) ?(closed_on = date 2026 1 26) ?(opening = 0) ?(purchases = 50000) ?(payments = 0) ?(interest = 874)
      ?(closing = 50874) ?(due = date 2026 2 20) ?(past_due = 0) ?(minimum = 3500) ?(late_fees = 0) ?(annual_fees = 0) () =
    Statement.make ~from_ ~closed_on ~opening ~purchases ~payments ~interest ~late_fees ~annual_fees ~transaction_fees:0 ~closing ~due ~past_due ~minimum
      ~interest_year:interest ~fees_year:(late_fees + annual_fees) ~parts:[ { part_purchases = purchases; part_interest = interest; part_closing = max 0 closing; part_pay_by = None; part_subject = []; part_rate = 24. } ] in
  check "statement: minimum above the closing balance refused" (mk ~minimum:50875 () = Error [ Minimum_outside_0_to_closing ]);
  check "statement: past due above the minimum refused" (mk ~past_due:3600 () = Error [ Past_due_above_minimum ]);
  check "statement: year-to-date interest below this statement's refused"
    (match mk () with Ok x -> Statement.make ~from_:x.from_ ~closed_on:x.closed_on ~opening:x.opening ~purchases:x.purchases ~payments:x.payments
       ~interest:x.interest ~late_fees:0 ~annual_fees:0 ~transaction_fees:0 ~closing:x.closing ~due:x.due ~past_due:0 ~minimum:x.minimum
       ~interest_year:(x.interest - 1) ~fees_year:0 ~parts:x.parts = Error [ Year_total_below_period ] | Error _ -> false);
  check "due: amount 0 refused" (Due.make ~statement_closed:jan1 ~due_on:(date 2026 1 22) ~deadline:(date 2026 1 22) ~left:0 ~statement_minimum:3500 = Error [ Due_amount_not_above_zero ]);
  check "due: deadline that isn't the next business day refused (due Sun Dec 20, 2026; deadline must be Mon Dec 21)"
    (Due.make ~statement_closed:(date 2026 11 25) ~due_on:(date 2026 12 20) ~deadline:(date 2026 12 20) ~left:100 ~statement_minimum:3500 = Error [ Deadline_not_next_business_day ]);
  let d1 = ok (Due.make ~statement_closed:jan1 ~due_on:(date 2026 1 22) ~deadline:(date 2026 1 22) ~left:500 ~statement_minimum:3500) in
  check "state: amounts due above the balance refused" (State.update t (s0 400) ~dues:[ d1 ] () = Error [ Amounts_due_above_balance ]);
  check "a correct statement is accepted" (Result.is_ok (mk ()));
  check "statement: closing that doesn't add up refused" (mk ~closing:50875 () = Error [ Closing_does_not_add_up ]);
  check "statement: due 20 days after close refused" (mk ~due:(date 2026 2 15) () = Error [ Due_under_21_days_after_close ]);
  check "statement: period ending before it starts refused" (mk ~closed_on:(date 2025 12 31) ~due:(date 2026 1 21) () = Error [ Period_ends_before_it_starts ]);
  check "statement: negative interest refused" (mk ~interest:(-1) ~closing:49999 () = Error [ Amount_below_zero ]);
  let f = s0 0 in
  check "state: unpaid interest above the balance refused" (match State.update t f ~balance:100 ~unpaid_interest:101 () with Error ps -> List.mem Unpaid_interest_outside_balance ps | Ok _ -> false);
  check "state: unpaid interest on a credit refused" (match State.update t f ~balance:(-100) ~unpaid_interest:1 () with Error ps -> List.mem Unpaid_interest_outside_balance ps | Ok _ -> false);
  check "state: balances that don't add up to the card refused (level 3)" (State.update t f ~balance:100 () = Error [ Balances_do_not_match_the_card ]);
  check "state: negative built-up interest refused" (match State.update t f ~accrued:(-0.5) () with Error ps -> List.mem Built_up_interest_below_zero ps | Ok _ -> false);
  check "state: next statement in the past refused" (State.update t f ~today:(date 2026 2 1) () = Error [ Next_statement_not_ahead ]);
  check "row: amount 0 refused" (Row.make ~on_:jan1 ~what:Paid ~amount:0 ~balance_after:0 () = Error [ Row_amount_not_above_zero ]);

  section "minimum interest charge and credit cap";
  check "terms: negative minimum interest refused" (Terms.make ~minimum_interest:(-1) ~limit:1 ~rate:1. ~due_day:(day 20) () = Error [ Minimum_interest_below_zero ]);
  check "terms: negative credit cap refused" (Terms.make ~credit_cap:(Some (-1)) ~limit:1 ~rate:1. ~due_day:(day 20) () = Error [ Credit_cap_below_zero ]);
  let tm = ok (Terms.make ~minimum_interest:200 ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  check "minimum $2: 40 cents of interest is charged as $2" (interest_charge tm 40.3 = 200);
  check "minimum $2: no interest stays no interest" (interest_charge tm 0.4 = 0);
  check "minimum $2: $8.74 stays $8.74" (interest_charge tm 873.9 = 874);
  check "default minimum 0: 40 cents stays 40 cents" (interest_charge t 40.3 = 40);
  let bal name rate = { min_percent = 1.; name; rate; grace = false; cap = None; fee = None; penalty = true; offer = None } in
  let t3 = ok (Terms.make ~more_balances:[ bal "B" 30.; bal "C" 25. ] ~limit:100000 ~rate:20. ~due_day:(day 20) ()) in
  let s3 = ok (open_card t3 ~on_:jan1 ~balance:0) in
  check "interest rounded once on the total: 278.4 + 418.6 + 100.5 = 797.5 -> 798 cents, the 2 missing cents to B (0.6) and C (0.5)"
    (split_interest t3 s3 [ 278.4; 418.6; 100.5 ] = [ 278; 419; 101 ]);
  check "fractions adding to under half a cent: nobody gets a cent (0.1 + 0.2 + 0.1)" (split_interest t3 s3 [ 10.1; 20.2; 30.1 ] = [ 10; 20; 30 ]);
  check "fractions adding to 2.6 cents: all three get one" (split_interest t3 s3 [ 10.9; 20.8; 30.9 ] = [ 11; 21; 31 ]);
  check "equal fractions: the cent goes to the higher rate (B 30 % before A 20 %)" (split_interest t3 s3 [ 100.5; 100.5; 0. ] = [ 100; 101; 0 ]);
  check "equal fractions and rates: to the larger interest" (let t2 = ok (Terms.make ~more_balances:[ bal "B" 20. ] ~limit:100000 ~rate:20. ~due_day:(day 20) ()) in
    split_interest t2 (ok (open_card t2 ~on_:jan1 ~balance:0)) [ 100.5; 300.5 ] = [ 100; 301 ]);
  let tc = ok (Terms.make ~credit_cap:(Some 100000) ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  check "cap at the limit: paying up to $1,000 past the balance allowed" (Result.is_ok (pay tc ~at:noon (s0 ~t:tc 50000) 150000));
  check "cap at the limit: one cent more refused" (pay tc ~at:noon (s0 ~t:tc 50000) 150001 = Error (Over_credit_cap 150000));
  let t0 = ok (Terms.make ~credit_cap:(Some 0) ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  check "cap 0: no credit allowed" (pay t0 ~at:noon (s0 ~t:t0 50000) 50001 = Error (Over_credit_cap 50000));
  check "opening with a credit above the cap refused" (open_card tc ~on_:jan1 ~balance:(-100001) = Error [ Credit_over_cap ]);

  section "minimum payment: formula";
  let tm ?(floor = 0) ?(base = Without_new_charges) ?(over = false) () =
    ok (Terms.make ~minimum:{ default_minimum with floor; base; add_over_limit = over } ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  (* closing $1,000.00 including $20.50 of this statement's interest *)
  check "without new charges: 1% of 979.50 + 20.50 = 30.295 -> to the cent $30.30" (new_minimum (tm ()) ~closing:100000 ~interest:2050 = 3030);
  check "whole balance (Citi): 1% of 1,000 + 20.50 = $30.50" (new_minimum (tm ~base:Whole_balance ()) ~closing:100000 ~interest:2050 = 3050);
  check "the floor wins when larger: $35" (new_minimum (tm ~floor:3500 ()) ~closing:100000 ~interest:2050 = 3500);
  check "over the limit added: $1,200 owed on a $1,000 limit -> + $200" (new_minimum (tm ~over:true ()) ~closing:120000 ~interest:0 = 1200 + 20000);

  section "minimum payment: on statements (default: $35 floor; no late fees here; borrow $500 Jan 1; statement Jan 26, due Feb 20)";
  let t_all = t in
  let t = ok (Terms.make ~late_fee_first:0 ~late_fee_repeat:0 ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  let s = fst (ok (borrow t (s0 ~t 0) 50000)) in
  let st1 = days t s 26 in
  let first = List.hd st1.statements in
  check "Jan 26 statement: minimum $35 (1% of 500 + 8.74 = 13.74 -> $14 is under the floor)" (first.minimum = 3500 && first.past_due = 0);
  check "one amount due: $35 by Feb 20" (match st1.dues with [ d ] -> d.left = 3500 && ds d.due_on = "2026-02-20" | _ -> false);
  let small = days t (fst (ok (borrow t (s0 0) 1200))) 26 in
  check "closing $12.00 (under the floor): minimum $12.00" ((List.hd small.statements).minimum = (List.hd small.statements).closing);
  let none = days t (s0 (-500)) 26 in
  check "closing in credit: minimum $0, nothing due" ((List.hd none.statements).minimum = 0 && none.dues = []);
  let early = days t (fst (ok (pay t ~at:noon (days t s 19) 5000))) 7 in
  check "a payment before the statement closes doesn't count toward it: minimum still $35" ((List.hd early.statements).minimum = 3500 && (List.hd early.dues).left = 3500);
  let part = fst (ok (pay t ~at:noon (days t st1 6) 1000)) in
  check "paying $10 after the statement: $25 left of the $35" ((List.hd part.dues).left = 2500);
  let feb = days t part 23 in
  let second = List.hd feb.statements in
  check (Printf.sprintf "Feb 23 statement: past due $25, minimum $25 + $35 = $60 (got %d, %d)" second.past_due second.minimum)
    (ds second.closed_on = "2026-02-23" && second.past_due = 2500 && second.minimum = 6000);
  check "two amounts due, oldest first" (match feb.dues with [ a; b ] -> a.left = 2500 && b.left = 3500 && Date.compare a.due_on b.due_on < 0 | _ -> false);
  let paid40 = fst (ok (pay t ~at:noon feb 4000)) in
  check "paying $40: the $25 past due is cleared first, $20 left of the $35" (match paid40.dues with [ b ] -> b.left = 2000 && ds b.due_on = "2026-03-20" | _ -> false);
  check "paying everything clears all amounts due" ((fst (ok (pay t ~at:noon feb feb.balance))).dues = []);

  let t = t_all in
  let s = fst (ok (borrow t (s0 0) 50000)) in
  ignore s;

  section "late fee and annual fee";
  check "late fee $30.01 refused (safe harbor $30)" (Terms.make ~late_fee_first:3001 ~limit:100000 ~rate:1. ~due_day:(day 20) () = Error [ Late_fee_above_safe_harbor ]);
  check "repeat late fee $41.01 refused (safe harbor $41)" (Terms.make ~late_fee_repeat:4101 ~limit:100000 ~rate:1. ~due_day:(day 20) () = Error [ Late_fee_above_safe_harbor ]);
  check "repeat fee lower than the first is allowed" (Result.is_ok (Terms.make ~late_fee_first:3000 ~late_fee_repeat:1000 ~limit:100000 ~rate:1. ~due_day:(day 20) ()));
  check "annual fee above 25% of the limit refused" (Terms.make ~annual_fee:25001 ~limit:100000 ~rate:1. ~due_day:(day 20) () = Error [ Annual_fee_above_quarter_of_limit ]);
  check "annual fee of 25% of the limit allowed" (Result.is_ok (Terms.make ~annual_fee:25000 ~limit:100000 ~rate:1. ~due_day:(day 20) ()));
  check "defaults: late fee $30 / $41, annual fee $0" (t.late_fee_first = 3000 && t.late_fee_repeat = 4100 && t.annual_fee = 0);
  (* borrow $500 Jan 1; Jan 26 statement, minimum $35 due Fri Feb 20; pay $10 on Feb 1 *)
  let s = fst (ok (borrow t (s0 0) 50000)) in
  let paid10 = fst (ok (pay t ~at:noon (days t s 31) 1000)) in
  let feb21, rows21, _ = end_of_day t (days t paid10 19) in
  check "no late fee on the deadline itself (Feb 20)" (List.for_all (fun (r : row) -> r.what <> Late_fee) (snd (let a, r, _ = end_of_day t (days t paid10 18) in (a, r))));
  check "late fee $30 charged Feb 21, the day after the deadline" (match List.filter (fun (r : row) -> r.what = Late_fee) rows21 with
    | [ r ] -> r.amount = 3000 && ds r.on_ = "2026-02-21" | _ -> false);
  check "the fee is added to the balance and to unpaid fees" (feb21.unpaid_fees = 3000);
  let feb23 = days t feb21 3 in
  let st2 = List.hd feb23.statements in
  check (Printf.sprintf "Feb 23 statement shows the fee; minimum = $25 past due + (1%% + interest + $30 fee) rounded up (got %d)" st2.minimum)
    (st2.late_fees = 3000 && st2.past_due = 2500 && st2.minimum = 2500 + new_minimum t ~closing:st2.closing ~interest:st2.interest ~late_fees:3000);
  let cleared = fst (ok (pay t ~at:noon feb23 2000)) in
  check "a payment clears fees first: $20 leaves $10 of the fee" (cleared.unpaid_fees = 1000 && cleared.unpaid_interest = feb23.unpaid_interest);
  let mar = days t feb23 33 in
  check "missing again within six periods: repeat fee $41" (List.exists (fun (st : statement) -> st.late_fees = 4100) mar.statements);
  (* a small minimum caps the fee *)
  let small = days t (fst (ok (borrow t (s0 0) 1200))) 54 in
  check "minimum $12.xx missed: late fee = that minimum, not $30" (match List.rev small.statements with
    | st1 :: st2 :: _ -> st2.late_fees = st1.minimum && st1.minimum < 3000 | _ -> false);
  (* paying the whole minimum after the cut-off on the deadline day is late *)
  let dl = days t s 50 in
  check "on Feb 20" (ds dl.today = "2026-02-20");
  let late_pay = fst (ok (pay t ~at:five_pm dl 3500)) in
  let _, r_late, _ = end_of_day t late_pay in
  check "paid in full at 5:00 p.m. on the deadline: late fee charged, then the payment counts" (match r_late with
    | a :: b :: _ -> a.what = Late_fee && b.what = Paid | _ -> List.exists (fun (r : row) -> r.what = Late_fee) r_late);
  let ontime = fst (ok (pay t ~at:(ok (Clock.make ~hour:16 ~minute:59)) dl 3500)) in
  let _, r_ok, _ = end_of_day t ontime in
  check "paid at 4:59 p.m.: no late fee" (List.for_all (fun (r : row) -> r.what <> Late_fee) r_ok);
  (* annual fee *)
  let ta = ok (Terms.make ~annual_fee:9500 ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  let a1, ra, _ = end_of_day ta (s0 ~t:ta 0) in
  check "annual fee $95 charged on the opening day" (match ra with [ r ] -> r.what = Annual_fee && r.amount = 9500 && ds r.on_ = "2026-01-01" | _ -> false);
  let a26 = days ta a1 25 in
  check "it appears on the first statement" ((List.hd a26.statements).annual_fees = 9500);
  let paid = fst (ok (pay ta ~at:noon a26 (a26.balance + 100))) in   (* paid off (with $1 over for trailing interest), so the card stays open *)
  let year = days ta paid 339 in
  let _, ry, _ = end_of_day ta year in
  check "and again on the anniversary, Jan 1, 2027" (ds year.today = "2027-01-01" && List.exists (fun (r : row) -> r.what = Annual_fee) ry);
  check "Feb 29 opening: anniversary Feb 28 in a common year" (anniversary (date 2028 2 29) (date 2029 2 28) && not (anniversary (date 2028 2 29) (date 2029 3 1)));

  section "penalty rate";
  check "penalty rate below the card's rate refused" (Terms.make ~penalty_rate:(Some 20.) ~limit:1 ~rate:24. ~due_day:(day 20) () = Error [ Penalty_rate_below_rate ]);
  check "no penalty rate allowed" (Result.is_ok (Terms.make ~penalty_rate:None ~limit:1 ~rate:24. ~due_day:(day 20) ()));
  check "default penalty rate 29.99%" (t.penalty_rate = Some 29.99);
  check "no default penalty rate when the card's rate is 29.99% or more" ((ok (Terms.make ~limit:1 ~rate:31. ~due_day:(day 20) ())).penalty_rate = None);
  (* borrow $500 Jan 1, 2026 and never pay: the Jan 26 statement's minimum is due Fri Feb 20 *)
  let unpaid = fst (ok (borrow t (s0 0) 50000)) in
  let stage_on d = (days t unpaid (days_between jan1 d)).stage in
  check "Apr 21 (60 days after Feb 20): still normal" (stage_on (date 2026 4 21) = Normal);
  check "Apr 22 (more than 60 days late): notice given, penalty starts Jun 6 (45 days)" (stage_on (date 2026 4 22) = Notice_given (date 2026 6 6));
  let jun6 = days t unpaid (days_between jan1 (date 2026 6 6)) in
  check "Jun 6: penalty at 29.99% / 360, first review Dec 6" ((match jun6.stage with
    | Penalty p -> ds p.since = "2026-06-06" && p.on_time = 0 && p.streak_alive && ds p.next_review = "2026-12-06" && p.lower_on = None | _ -> false)
    && abs_float (daily_rate t jun6 -. 0.2999 /. 360.) < 1e-12);
  check "a card with no penalty rate stays normal" (let tn = ok (Terms.make ~penalty_rate:None ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
    (days tn (fst (ok (borrow tn (s0 ~t:tn 0) 50000))) 200).stage = Normal);
  (* from Jun 6: pay every amount due in full on its deadline; 'late' amounts are paid that many days after their deadline;
     'never' ones are not paid *)
  let rec play ?(late = []) ?(never = []) t s n = if n = 0 then s else
    let s = List.fold_left (fun s (d : due) ->
        let k = ds d.due_on in
        let pay_day = match List.assoc_opt k late with Some n -> add_days d.deadline n | None -> d.deadline in
        if Date.compare pay_day s.today = 0 && not (List.mem k never) then fst (ok (pay t ~at:noon s d.left)) else s) s s.dues in
    let s', _, _ = end_of_day t s in play ~late ~never t s' (n - 1) in
  (* paid off on Jun 6: every later statement has a $0 minimum, met on time, so they count toward the six *)
  let paid_off = fst (ok (pay t ~at:noon jun6 (jun6.balance + 1000))) in
  let at d = days t paid_off (days_between jun6.today d) in
  check "paid off: a $0 minimum counts as on time (Jul 21: 2 of 6)"
    (match (at (date 2026 7 21)).stage with Penalty p -> p.on_time = 2 && p.streak_alive | _ -> false);
  check "paid off: six done with the Nov 20 statement, normal from Nov 26 (before the Dec 6 review)"
    ((match (at (date 2026 11 25)).stage with Penalty _ -> true | _ -> false) && (at (date 2026 11 26)).stage = Normal);
  let start = fst (ok (pay t ~at:noon jun6 (List.fold_left (fun a (d : due) -> a + d.left) 0 jun6.dues))) in
  let upto d st = days_between start.today d |> fun n -> play t st n in
  let six = upto (date 2026 11 25) start in
  check "six on time (Jun 20 - Nov 20): return set for Nov 26, the day after the next statement (Nov 25)"
    (match six.stage with Penalty p -> p.lower_on = Some (date 2026 11 26) | _ -> false);
  let cured = play t six 1 in
  check "Nov 26: back to normal at 24%" (cured.stage = Normal && abs_float (daily_rate t cured -. 0.24 /. 360.) < 1e-12);
  let four = upto (date 2026 9 25) start in
  check "after four (Jun-Sep): still penalty, 4 on time" (match four.stage with Penalty p -> p.on_time = 4 && p.streak_alive | _ -> false);
  let t45 = ok (Terms.make ~review_return:(Days_after_review 45) ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  check "review return 46 days refused (1026.59(b)(2))" (Terms.make ~review_return:(Days_after_review 46) ~limit:1 ~rate:24. ~due_day:(day 20) () = Error [ Review_return_outside_0_to_45_days ]);
  check "review return -1 days refused" (Terms.make ~review_return:(Days_after_review (-1)) ~limit:1 ~rate:24. ~due_day:(day 20) () = Error [ Review_return_outside_0_to_45_days ]);
  check "review return 0 and 45 days allowed" (Result.is_ok (Terms.make ~review_return:(Days_after_review 0) ~limit:1 ~rate:24. ~due_day:(day 20) ())
    && Result.is_ok (Terms.make ~review_return:(Days_after_review 45) ~limit:1 ~rate:24. ~due_day:(day 20) ()));
  check "default review return: the next statement period" (t.review_return = Next_statement_period);
  let late10d = play ~late:[ ("2026-08-20", 10) ] t start (days_between start.today (date 2026 12 7)) in
  check "default: the clean Dec 6 review sets the return for Dec 27, the day after the next statement (Dec 26)"
    (match late10d.stage with Penalty p -> p.lower_on = Some (date 2026 12 27) | _ -> false);
  check "default: penalty on Dec 26, normal on Dec 27"
    ((match (days t late10d (days_between (date 2026 12 7) (date 2026 12 26))).stage with Penalty _ -> true | _ -> false)
     && (days t late10d (days_between (date 2026 12 7) (date 2026 12 27))).stage = Normal);
  let late10_0 = play ~late:[ ("2026-08-20", 10) ] (ok (Terms.make ~review_return:(Days_after_review 0) ~limit:100000 ~rate:24. ~due_day:(day 20) ())) start (days_between start.today (date 2026 12 7)) in
  check "0 days: normal on the review day itself (Dec 6)" (late10_0.stage = Normal);
  (* the rest of the review tests use 45 days *)
  let t = t45 in
  let late10 = play ~late:[ ("2026-08-20", 10) ] t start (days_between start.today (date 2027 1 21)) in
  check "Aug 20 paid 10 days late: the six-payment path closes" (match (play ~late:[ ("2026-08-20", 10) ] t start (days_between start.today (date 2026 9 1))).stage with
    | Penalty p -> not p.streak_alive | _ -> false);
  check "... but nothing went 60 days late: the Dec 6 review is clean, the rate returns 45 days later (Jan 20, 2027)"
    (late10.stage = Normal && (match (play ~late:[ ("2026-08-20", 10) ] t start (days_between start.today (date 2027 1 19))).stage with
       | Penalty p -> p.lower_on = Some (date 2027 1 20) | _ -> false));
  (* the review decided on Dec 6 (return Jan 20, 2027); then payments stop: the Dec 20 minimum is never paid *)
  let decided = play ~late:[ ("2026-08-20", 10) ] t start (days_between start.today (date 2026 12 7)) in
  let after = fun d -> days t decided (days_between (date 2026 12 7) d) in
  check "a miss during the 45-day wait doesn't cancel the decided return: normal on Jan 20, 2027" ((after (date 2027 1 20)).stage = Normal);
  check "the Dec 20 minimum's clock ran through the wait: Feb 18 (day 60) still normal" ((after (date 2027 2 18)).stage = Normal);
  check "Feb 19 (day 61): notice again, penalty from Apr 5, 2027" ((after (date 2027 2 19)).stage = Notice_given (date 2027 4 5));
  let stopped = days t (upto (date 2026 8 1) start) (days_between (date 2026 8 1) (date 2027 6 30)) in
  check "payments stop after July: more than 60 days late, the Dec 6 and Jun 6 reviews fail, still penalty"
    (match stopped.stage with Penalty p -> p.lower_on = None && not p.streak_alive | _ -> false);
  let shifted = play ~never:[ "2026-08-20" ] t start (days_between start.today (date 2027 1 21)) in
  check "Aug 20 skipped but later ones paid in full: payments clear the oldest first, nothing stays 60 days late, so the Dec 6 review is clean"
    (shifted.stage = Normal);
  let again = days t cured 120 in
  check "back to normal, then stop paying: a second notice" (match again.stage with Notice_given _ | Penalty _ -> true | Normal -> false);

  section "deadline: cut-off time and business days";
  check "time 24:00 refused" (Clock.make ~hour:24 ~minute:0 = Error [ Time_outside_the_day ]);
  check "cut-off 4:59 p.m. refused (12 CFR 1026.10(b)(2)(ii))" (Terms.make ~cutoff:(ok (Clock.make ~hour:16 ~minute:59)) ~limit:1 ~rate:1. ~due_day:(day 20) () = Error [ Cutoff_before_5pm ]);
  check "cut-off 8 p.m. allowed" (Result.is_ok (Terms.make ~cutoff:(ok (Clock.make ~hour:20 ~minute:0)) ~limit:1 ~rate:1. ~due_day:(day 20) ()));
  check "default cut-off 5 p.m." (t.cutoff = five_pm);
  let t = terms 100000 24. in
  let s = fst (ok (borrow t (s0 ~t 0) 50000)) in
  let jan10 = days t s 9 in
  let made, r = ok (pay t ~at:(ok (Clock.make ~hour:16 ~minute:59)) jan10 10000) in
  check "paid at 4:59 p.m.: counts today" (r <> None && made.balance = jan10.balance - 10000);
  let late, r2 = ok (pay t ~at:five_pm jan10 10000) in
  check "paid at 5:00 p.m.: waits, no row today, balance unchanged" (r2 = None && late.balance = jan10.balance && late.pending = [ 10000 ]);
  let next, posted, _ = end_of_day t late in
  check "it counts the next morning, dated Jan 11" ((match List.rev posted with x :: _ -> x.what = Paid && ds x.on_ = "2026-01-11" | [] -> false) && next.pending = []);
  check "today's interest is on the balance without it" (let a, _, _ = end_of_day t made in next.accrued > a.accrued);
  check "due date on a Sunday: deadline the Monday" (ds (deadline_for (date 2026 12 20)) = "2026-12-21");
  check "due date on a holiday (MLK Day, Jan 19, 2026): deadline the next day" (ds (deadline_for (date 2026 1 19)) = "2026-01-20");
  check "due date on a business day: deadline the same day" (ds (deadline_for (date 2026 2 20)) = "2026-02-20");
  (* a card due on the 20th; the Nov 25 statement's minimum is due Sun Dec 20 *)
  let nov = days t (fst (ok (borrow t (ok (open_card t ~on_:(date 2026 11 1) ~balance:0)) 50000))) 25 in
  check "Nov 25 statement due Sun Dec 20, deadline Mon Dec 21" (match nov.dues with [ d ] -> ds d.due_on = "2026-12-20" && ds d.deadline = "2026-12-21" | _ -> false);
  let dec21 = days t nov 25 in
  check "on Mon Dec 21 nothing is past due yet" (ds dec21.today = "2026-12-21" && past_due_on dec21 dec21.today = 0);
  let paid21 = fst (ok (pay t ~at:noon dec21 3500)) in
  check "paying on Mon Dec 21 is on time: nothing past due on Dec 22" (past_due_on paid21 (date 2026 12 22) = 0 && paid21.dues = []);
  check "not paying: past due on Dec 22" (past_due_on dec21 (date 2026 12 22) = 3500);

  section "grace period (level 2)";
  let g = ok (Terms.make ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  check "default: grace period, back after 1 statement paid in full" (g.grace = Grace_period 1);
  check "regain 3 refused" (Terms.make ~grace:(Grace_period 3) ~limit:1 ~rate:1. ~due_day:(day 20) () = Error [ Grace_regain_not_1_or_2 ]);
  check "28 days before due: some due dates (weekend Feb 20s) fall after the next statement, refused with a grace period"
    (match Terms.make ~statement_rule:(Days_before_due 28) ~limit:1 ~rate:1. ~due_day:(day 20) () with
     | Error ps -> List.for_all (function Grace_deadline_after_next_statement _ -> true | _ -> false) ps | Ok _ -> false);
  check "... and allowed without one" (Result.is_ok (Terms.make ~grace:No_grace_period ~statement_rule:(Days_before_due 28) ~limit:1 ~rate:1. ~due_day:(day 20) ()));
  let fresh = ok (open_card g ~on_:jan1 ~balance:0) in
  check "a new card at $0 starts in grace" (fresh.in_grace);
  check "a card that starts with a balance starts out of grace" (not (ok (open_card g ~on_:jan1 ~balance:5000)).in_grace);
  let r = 0.24 /. 360. in
  let grow n = (1. +. r) ** float_of_int n -. 1. in
  let bought = fst (ok (borrow g fresh 50000)) in
  let jan27 = days g bought 26 in
  let st1 = List.hd jan27.statements in
  check "in grace: the Jan 26 statement charges no interest on the $500 purchase" (st1.interest = 0 && st1.closing = 50000 && jan27.accrued = 0.);
  check "its window: due Feb 20, interest on it held" (match jan27.window with Some w -> w.holds_statement && w.statement = 50000 && ds w.deadline = "2026-02-20" | None -> false);
  let feb1 = days g jan27 5 in
  let feb1b = fst (ok (borrow g feb1 5000)) in
  let feb10 = days g feb1b 9 in
  (* paid in full by Feb 20 *)
  let full = fst (ok (pay g ~at:noon feb10 50000)) in
  let full24 = days g full (days_between (date 2026 2 10) (date 2026 2 24)) in
  let st2 = List.hd full24.statements in
  check "paid in full by the due date: the held interest is dropped, the Feb 23 statement charges $0, closing $50 (the Feb 1 purchase)"
    (st2.interest = 0 && st2.closing = 5000 && full24.in_grace && full24.paid_in_a_row = 2);
  (* paid $400 of $500 by Feb 20 *)
  let part = fst (ok (pay g ~at:noon feb10 40000)) in
  let part24 = days g part (days_between (date 2026 2 10) (date 2026 2 24)) in
  let st3 = List.hd part24.statements in
  let expect = Float.round (10000. *. grow 28 +. 5000. *. grow 23) in
  check (Printf.sprintf "$400 of $500 paid: interest only on the $100 left, from Jan 27 (28 days), plus the $50 from Feb 1 (23 days) = %.0f cents" expect)
    (float_of_int st3.interest = expect);
  check "not in grace after that" (not part24.in_grace && part24.paid_in_a_row = 0);
  check "balance subject to interest rate: $0 (no rows) on a statement whose interest grace dropped" ((List.hd st2.parts).part_subject = []);
  check (Printf.sprintf "... and, grace lost, the held days count: balance subject x rate x 28 days = the interest (%s)"
           (String.concat ", " (List.map (fun (r, b) -> Printf.sprintf "%.2f%% %d" r b) (List.hd st3.parts).part_subject)))
    (match (List.hd st3.parts).part_subject with
     | [ (24., b) ] -> Float.abs (float_of_int b *. r *. 28. -. float_of_int st3.interest) <= 2.
     | _ -> false);
  check "never interest for days before the statement (Jan 1-26)" (float_of_int st3.interest < 10000. *. grow 54);
  (* out of grace: the Feb 23 statement paid in full on Mar 5; a $30 purchase on Mar 1 *)
  let back regain =
    let g = ok (Terms.make ~grace:(Grace_period regain) ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
    let s = days g part24 (days_between (date 2026 2 24) (date 2026 3 1)) in
    let s = fst (ok (borrow g s 3000)) in
    let s = days g s 4 in
    let s = fst (ok (pay g ~at:noon s st3.closing)) in
    days g s (days_between (date 2026 3 5) (date 2026 3 27)) in
  let b1 = back 1 and b2 = back 2 in
  let st4 = List.hd b1.statements in
  let trailing = Float.round (float_of_int st3.closing *. grow 9) in
  check (Printf.sprintf "regain 1: the Mar 26 statement charges only trailing interest on the Feb 23 balance (Feb 24 - Mar 4, %.0f cents); the Mar 1 purchase is interest-free" trailing)
    (float_of_int st4.interest = trailing && b1.in_grace);
  check "regain 2: the Mar 1 purchase builds interest too, and the grace period isn't back yet (1 of 2)"
    ((List.hd b2.statements).interest > st4.interest && not b2.in_grace && b2.paid_in_a_row = 1);
  check "regain 2: once the Mar 26 statement is paid in full too, back in grace"
    (let g2 = ok (Terms.make ~grace:(Grace_period 2) ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
     let s = fst (ok (pay g2 ~at:noon b2 (List.hd b2.statements).closing)) in
     let s = days g2 s (days_between (date 2026 3 27) (date 2026 4 21)) in s.in_grace && s.paid_in_a_row = 2);

  section "two balances (level 3)";
  let two ?(grace = No_grace_period) ?(b_grace = true) ?cap ?penalty_rate ra rb =
    ok (Terms.make ~grace ?penalty_rate ~more_balances:[ { min_percent = 1.; name = "B"; rate = rb; grace = b_grace; cap; fee = None; penalty = true; offer = None } ] ~limit:200000 ~rate:ra ~due_day:(day 20) ()) in
  check "a negative cap refused" (match Terms.make ~more_balances:[ { min_percent = 1.; name = "B"; rate = 1.; grace = true; cap = Some (-1); fee = None; penalty = true; offer = None } ] ~limit:1 ~rate:1. ~due_day:(day 20) () with
    | Error ps -> List.mem Balance_cap_below_zero ps | Ok _ -> false);
  let t2 = two ~cap:50000 18. 28. in
  let o = ok (open_card t2 ~on_:jan1 ~balance:0) in
  check "two balances start at $0" (List.map (fun (p : part) -> p.amount) o.parts = [ 0; 0 ]);
  check "B's cap: at most $500 in it" (available_in t2 o 1 = 50000 && act t2 o (Borrow_in (1, 50001)) = Error (Over_available 50000));
  check "no balance 3" (act t2 o (Borrow_in (2, 100)) = Error No_such_balance);
  let o = fst (ok (borrow_in t2 (fst (ok (borrow_in t2 o 0 50000))) 1 30000)) in
  check "$500 in A, $300 in B, card balance $800, one limit: $1,200 left" (List.map (fun (p : part) -> p.amount) o.parts = [ 50000; 30000 ] && o.balance = 80000 && available t2 o = 120000);
  let r18 = 0.18 /. 360. and r28 = 0.28 /. 360. in
  let g r n = (1. +. r) ** float_of_int n -. 1. in
  let jan27 = days t2 o 26 in
  let st = List.hd jan27.statements in
  let ia = Float.round (50000. *. g r18 26) and ib = Float.round (30000. *. g r28 26) in
  check (Printf.sprintf "each balance's interest at its own rate: A %.0f, B %.0f cents; statement total and parts" ia ib)
    (List.map (fun (p : statement_part) -> float_of_int p.part_interest) st.parts = [ ia; ib ] && float_of_int st.interest = ia +. ib
     && List.map (fun (p : statement_part) -> p.part_closing) st.parts = List.map (fun (p : part) -> p.amount) jan27.parts);
  check "one minimum on the total: 1% of $800 + interest -> under the $35 floor: $35" (st.minimum = 3500);
  let pay_on s a = fst (ok (pay t2 ~at:noon s a)) in
  let amounts (s : state) = List.map (fun (p : part) -> p.amount) s.parts in
  let a0 = amounts jan27 in
  let p20 = pay_on jan27 2000 in
  check "$20 (under the minimum): all to A, the lowest rate" (amounts p20 = [ List.nth a0 0 - 2000; List.nth a0 1 ]);
  let p135 = pay_on jan27 13500 in
  check "$135: the $35 minimum to A, the $100 above it to B, the highest rate (12 CFR 1026.53)"
    (amounts p135 = [ List.nth a0 0 - 3500; List.nth a0 1 - 10000 ]);
  let split2 = pay_on (pay_on jan27 2000) 11500 in
  check "the same $135 paid as $20 then $115: the same split (the minimum is what is left of it this period)" (amounts split2 = amounts p135);
  let big = pay_on jan27 (List.nth a0 1 + 10000) in
  check "more above the minimum than B owes: B cleared, the rest to A" (amounts big = [ List.nth a0 0 - 10000 + 3500 - 3500; 0 ] || amounts big = [ List.nth a0 0 - 10000; 0 ]);
  let over = pay_on jan27 (jan27.balance + 5000) in
  check "paying $50 more than everything: both $0, a $50 credit on the card" (amounts over = [ 0; 0 ] && over.balance = -5000);
  let used = fst (ok (borrow_in t2 over 1 8000)) in
  check "the credit is used by the next transaction, whatever its balance: $30 into B" (amounts used = [ 0; 3000 ] && used.balance = 3000);
  (* equal rates: in proportion *)
  let te = two 20. 20. in
  let e = fst (ok (borrow_in te (fst (ok (borrow_in te (ok (open_card te ~on_:jan1 ~balance:0)) 0 20000))) 1 10000)) in
  check "equal rates, $30.01 (no minimum yet: all above it): in proportion 2:1, $20.01 and $10.00 (the leftover cent to A)"
    (List.map (fun (p : part) -> p.amount) (fst (ok (pay te ~at:noon e 3001))).parts = [ 20000 - 2001; 10000 - 1000 ]);
  check "equal rates, one at $0: all to the other" (let e1 = fst (ok (borrow_in te (ok (open_card te ~on_:jan1 ~balance:0)) 1 10000)) in
    List.map (fun (p : part) -> p.amount) (fst (ok (pay te ~at:noon e1 4000))).parts = [ 0; 6000 ]);
  (* card fees: always into A, the purchase balance *)
  let unpaid = days t2 o 52 in
  check "late fee (Feb 21) into A" ((List.nth unpaid.parts 0).unpaid_fees = 3000 && (List.nth unpaid.parts 1).unpaid_fees = 0);
  let t3 = two 28. 18. in
  let o3 = fst (ok (borrow_in t3 (ok (open_card t3 ~on_:jan1 ~balance:0)) 0 50000)) in
  check "B at a lower rate (18 %, A 28 %): the late fee still goes into A, the purchase balance" ((List.nth (days t3 o3 52).parts 0).unpaid_fees = 3000 && (List.nth (days t3 o3 52).parts 1).unpaid_fees = 0);
  (* penalty: on every balance, unless a balance's own rate is higher *)
  let t35 = ok (Terms.make ~penalty_rate:(Some 29.99) ~more_balances:[ { min_percent = 1.; name = "B"; rate = 35.; grace = true; cap = None; fee = None; penalty = true; offer = None } ] ~limit:200000 ~rate:18. ~due_day:(day 20) ()) in
  let p35 = days t35 (fst (ok (borrow_in t35 (fst (ok (borrow_in t35 (ok (open_card t35 ~on_:jan1 ~balance:0)) 0 50000))) 1 10000))) (days_between jan1 (date 2026 6 7)) in
  check "a penalty rate below a balance's rate is allowed: in the penalty stage A goes to 29.99%, B keeps its higher 35%"
    ((match p35.stage with Penalty _ -> true | _ -> false) && rate_of t35 p35 0 = 29.99 && rate_of t35 p35 1 = 35.);
  check "a penalty rate below every balance's rate is still refused (it would never apply)"
    (Terms.make ~penalty_rate:(Some 10.) ~more_balances:[ { min_percent = 1.; name = "B"; rate = 35.; grace = true; cap = None; fee = None; penalty = true; offer = None } ] ~limit:1 ~rate:18. ~due_day:(day 20) () = Error [ Penalty_rate_below_rate ]);
  let tno = ok (Terms.make ~more_balances:[ { min_percent = 1.; name = "B"; rate = 28.; grace = true; cap = None; fee = None; penalty = false; offer = None } ] ~limit:200000 ~rate:18. ~due_day:(day 20) ()) in
  let pno = days tno (fst (ok (borrow_in tno (ok (open_card tno ~on_:jan1 ~balance:0)) 0 50000))) (days_between jan1 (date 2026 6 7)) in
  check "a balance not subject to the penalty keeps its rate in the penalty stage (A 29.99%, B 28%)" (rate_of tno pno 0 = 29.99 && rate_of tno pno 1 = 28.);
  check "default penalty rate: none when any balance is at 29.99% or more" ((two 18. 35.).penalty_rate = None && (two 18. 28.).penalty_rate = Some 29.99);
  let tp = two 18. 28. in
  let op = fst (ok (borrow_in tp (fst (ok (borrow_in tp (ok (open_card tp ~on_:jan1 ~balance:0)) 0 50000))) 1 10000)) in
  let pen = days tp op (days_between jan1 (date 2026 6 7)) in
  check "penalty stage: both balances at 29.99%" ((match pen.stage with Penalty _ -> true | _ -> false) && rate_of tp pen 0 = 29.99 && rate_of tp pen 1 = 29.99);
  (* grace with two balances: A $1,000 at 20%, B $500 at 28%; $600 paid by the due date *)
  let tg = two ~grace:(Grace_period 1) 20. 28. in
  let og = fst (ok (borrow_in tg (fst (ok (borrow_in tg (ok (open_card tg ~on_:jan1 ~balance:0)) 0 100000))) 1 50000)) in
  let g27 = days tg og 26 in
  check "in grace: the Jan 26 statement charges no interest on either balance" ((List.hd g27.statements).interest = 0);
  let paid600 = days tg (fst (ok (pay tg ~at:noon (days tg g27 14) 60000))) (days_between (date 2026 2 10) (date 2026 2 24)) in
  let st2 = List.hd paid600.statements in
  let r20 = 0.20 /. 360. in
  let want = Float.round (90000. *. g r20 28) in
  check (Printf.sprintf "$600 of $1,500: $35 to A, $565 to B (clears its $500, $65 more to A); A charged on its $900 left from Jan 27 (%.0f), B nothing" want)
    (List.map (fun (p : statement_part) -> float_of_int p.part_interest) st2.parts = [ want; 0. ] && not paid600.in_grace);
  let full = days tg (fst (ok (pay tg ~at:noon (days tg g27 14) 150000))) (days_between (date 2026 2 10) (date 2026 2 24)) in
  check "the whole $1,500 paid: no interest on either, still in grace" ((List.hd full.statements).interest = 0 && full.in_grace);
  let tn = two ~grace:(Grace_period 1) ~b_grace:false 20. 28. in
  let on_ = fst (ok (borrow_in tn (fst (ok (borrow_in tn (ok (open_card tn ~on_:jan1 ~balance:0)) 0 100000))) 1 50000)) in
  let n27 = days tn on_ 26 in
  check (Printf.sprintf "B without a grace period builds interest from day one, A doesn't (B %d)" (List.nth (List.hd n27.statements).parts 1).part_interest)
    ((List.nth (List.hd n27.statements).parts 0).part_interest = 0 && float_of_int (List.nth (List.hd n27.statements).parts 1).part_interest = Float.round (50000. *. g r28 26));

  section "transaction fees (level 3)";
  let tf = ok (Terms.make ~grace:No_grace_period ~more_balances:[ { min_percent = 1.; name = "B"; rate = 28.; grace = false; cap = None; fee = Some { flat = 1000; percent_of = 5.; into_first = false }; penalty = true; offer = None } ] ~limit:60000 ~rate:18. ~due_day:(day 20) ()) in
  check "a negative fee refused" (match Terms.make ~more_balances:[ { min_percent = 1.; name = "B"; rate = 1.; grace = true; cap = None; fee = Some { flat = -1; percent_of = 5.; into_first = false }; penalty = true; offer = None } ] ~limit:1 ~rate:1. ~due_day:(day 20) () with
    | Error ps -> List.mem Transaction_fee_below_zero ps | Ok _ -> false);
  let f0 = ok (open_card tf ~on_:jan1 ~balance:0) in
  let s5, rows5 = ok (borrow_in tf f0 1 50000) in
  check "$500 into B: $500 plus a $25 fee (5% is more than $10), both in B, two rows"
    ((List.nth s5.parts 1).amount = 52500 && (List.nth s5.parts 1).unpaid_fees = 2500 && List.map (fun (r : Row.t) -> (r.what, r.amount)) rows5 = [ (Borrowed, 50000); (Transaction_fee, 2500) ]);
  check "$100 into B: the $10 flat fee" ((List.nth (fst (ok (borrow_in tf f0 1 10000))).parts 1).amount = 11000);
  check "into A: no fee" ((fst (ok (borrow_in tf f0 0 10000))).balance = 10000);
  let full = fst (ok (borrow_in tf f0 1 60000)) in
  check "the transaction must fit the $600 limit; its $30 fee may take the card over it" (full.balance = 63000 && act tf f0 (Borrow_in (1, 60001)) = Error (Over_available 60000));
  check "the statement shows the fees" ((List.hd (days tf s5 26).statements).transaction_fees = 2500);
  check "a payment clears B's fee first (fees, then interest, then borrowed)" ((List.nth (fst (ok (pay tf ~at:noon s5 3000))).parts 1).unpaid_fees = 0);

  section "payment settings (level 3)";
  let three ?minimum_to ?judged_on () = ok (Terms.make ~grace:No_grace_period ?minimum_to ?judged_on
      ~more_balances:[ { min_percent = 1.; name = "B"; rate = 28.; grace = true; cap = None; fee = None; penalty = true; offer = None } ] ~limit:200000 ~rate:18. ~due_day:(day 20) ()) in
  let setup t = let o = ok (open_card t ~on_:jan1 ~balance:0) in
    days t (fst (ok (borrow_in t (fst (ok (borrow_in t o 0 50000))) 1 30000))) 26 in
  let amts (s : state) = List.map (fun (p : part) -> p.amount) s.parts in
  let after t a = let s = setup t in (amts s, amts (fst (ok (pay t ~at:noon s a)))) in
  let b0, lo = after (three ()) 13500 in
  let _, pr = after (three ~minimum_to:In_proportion ()) 13500 in
  let _, hi = after (three ~minimum_to:Highest_rate_first ()) 13500 in
  check "minimum to the lowest rate (default): $35 to A, $100 to B" (lo = [ List.nth b0 0 - 3500; List.nth b0 1 - 10000 ]);
  check "minimum in proportion: the $35 split by what each owes, the $100 to B"
    (let a = List.nth b0 0 and b = List.nth b0 1 in let sa = 3500 * a / (a + b) in let sb = 3500 * b / (a + b) in
     let sa = sa + (3500 - sa - sb) in pr = [ a - sa; b - (3500 - sa) - 10000 ]);
  check "minimum to the highest rate: all $135 to B" (hi = [ List.nth b0 0; List.nth b0 1 - 13500 ]);
  (* statement first: after the Jan 26 statement, $300 more into B; $500 above the minimum *)
  let judge j = let t = three ~judged_on:j () in let s = setup t in
    let s = fst (ok (borrow_in t s 1 30000)) in amts (fst (ok (pay t ~at:noon s 53500))) , amts s in
  let pd, before = judge Payment_day and sf, _ = judge Statement_first in
  check "payment day: the $500 excess goes to B as it is now (its $300 on the statement and the new $300)"
    (pd = [ List.nth before 0 - 3500; List.nth before 1 - 50000 ]);
  check "statement first: B's statement amount first, then the rest of the statement (A), new transactions last"
    (let b_stmt = 30000 + (List.nth before 1 - 30000 - 30000) in
     List.nth sf 1 = List.nth before 1 - b_stmt && List.nth sf 0 = List.nth before 0 - 3500 - (50000 - b_stmt));
  (* a fee into A *)
  let tfa = ok (Terms.make ~grace:No_grace_period ~more_balances:[ { min_percent = 1.; name = "C"; rate = 18.; grace = false; cap = None; fee = Some { flat = 500; percent_of = 5.; into_first = true }; penalty = true; offer = None } ] ~limit:200000 ~rate:18. ~due_day:(day 20) ()) in
  check "a fee set to go into A: $300 into C, its $15 fee into A"
    (amts (fst (ok (borrow_in tfa (ok (open_card tfa ~on_:jan1 ~balance:0)) 1 30000))) = [ 1500; 30000 ]);

  section "minimum percent per balance, equal rates";
  let mins = { default_minimum with floor = 0 } in
  let tpb pb ?equal_rates ?(oa = None) ?(ob = None) ?(rate = 0.) () = ok (Terms.make ~minimum:mins ~grace:No_grace_period ?equal_rates ?first_offer:oa
      ~more_balances:[ { min_percent = pb; name = "B"; rate; grace = false; cap = None; fee = None; penalty = true; offer = ob } ] ~limit:200000 ~rate ~due_day:(day 20) ()) in
  let opened t = let s = ok (open_card t ~on_:jan1 ~balance:0) in let s = fst (ok (borrow t s 50000)) in fst (ok (borrow_in t s 1 50000)) in
  let first_min t = match (days t (opened t) 26).statements with st :: _ -> st.minimum | [] -> -1 in
  check "A 1% of $500 + B 5% of $500 = $30.00 (each balance its own percent)" (first_min (tpb 5. ()) = 3000);
  check "every balance at 1%: the same as 1% of the whole, $10.00" (first_min (tpb 1. ()) = 1000);
  let off m = Some { offer_rate = 0.; months = m } in
  let after_pay equal_rates = let t = tpb 1. ~equal_rates ~oa:(off 6) ~ob:(off 12) ~rate:18. () in
    let s = days t (opened t) 31 in List.map (fun (p : part) -> p.amount) (fst (ok (pay t ~at:noon s 10000))).parts in
  let ap = after_pay Share_in_proportion and asf = after_pay Soonest_end_first in
  check "A and B both at 0%: $100 shared in proportion ($50 each)" (List.nth ap 0 = List.nth ap 1 && List.nth ap 0 < 50000);
  check "soonest end date first: all $100 to A (its offer ends first)" (List.nth asf 1 - List.nth asf 0 = 10000 && List.nth asf 1 = List.nth ap 1 + 5000);

  section "promotional rate (level 4)";
  check "an offer shorter than 6 months refused (12 CFR 1026.55(b)(1))"
    (match Terms.make ~first_offer:{ offer_rate = 0.; months = 5 } ~limit:1 ~rate:20. ~due_day:(day 20) () with Error ps -> List.mem Offer_shorter_than_6_months ps | Ok _ -> false);
  let tp0 = ok (Terms.make ~first_offer:{ offer_rate = 0.; months = 6 } ~limit:100000 ~rate:20. ~due_day:(day 20) ()) in
  let p0 = fst (ok (borrow tp0 (ok (open_card tp0 ~on_:jan1 ~balance:0)) 50000)) in
  let rec minimums t (s : state) until = if Date.compare s.today until >= 0 then s else
      let s = List.fold_left (fun s (d : due) -> if Date.compare d.deadline s.today = 0 && d.left > 0 then fst (ok (pay t ~at:noon s d.left)) else s) s s.dues in
      minimums t (days t s 1) until in
  let only_min = minimums tp0 p0 (date 2026 7 1) in
  check "0% for 6 months from Jan 1 (minimums paid): A at 0% on Jun 30, 20% from Jul 1"
    (rate_of tp0 (minimums tp0 p0 (date 2026 6 30)) 0 = 0. && rate_of tp0 only_min 0 = 20.);
  check "never paid: the penalty rate (from Jun 6) replaces the offer while it lasts (55(b)(4))" (rate_of tp0 (days tp0 p0 160) 0 = 29.99);
  (* 24 months at 0%: the penalty comes and goes inside the offer; back to 0%, not 20% (comment 55(b)(4)-3.iv.C) *)
  let t24 = ok (Terms.make ~first_offer:{ offer_rate = 0.; months = 24 } ~limit:100000 ~rate:20. ~due_day:(day 20) ()) in
  let q = days t24 (fst (ok (borrow t24 (ok (open_card t24 ~on_:jan1 ~balance:0)) 50000))) 160 in
  let in_pen = (match q.stage with Penalty _ -> true | _ -> false) in
  let q = fst (ok (pay t24 ~at:noon q q.balance)) in
  let back = minimums t24 q (date 2027 6 1) in
  check "penalty inside a 24-month offer: 29.99% during it" (in_pen && rate_of t24 q 0 = 29.99);
  check "after the penalty ends (offer still running): back to 0%, not 20%"
    ((match back.stage with Normal -> true | _ -> false) && rate_of t24 back 0 = 0.);
  check "and 20% once the offer's 24 months are over" (rate_of t24 (minimums t24 back (date 2028 1 1)) 0 = 20.);
  check "paying only minimums during the offer: no interest charged on any statement through Jun"
    (List.for_all (fun (st : statement) -> st.interest = 0) only_min.statements);
  check "the leftover builds interest from Jul 1 (the card is out of grace after not paying in full)"
    (let j = days tp0 only_min 10 in j.accrued > 0.);

  section "deferred interest (level 4)";
  check "a deferred plan shorter than 6 months refused (12 CFR 1026.55(b)(1))"
    (match Terms.make ~deferred:{ d_months = 5; d_min_percent = 1.; d_rate = 20.; d_penalty = true} ~limit:1 ~rate:20. ~due_day:(day 20) () with Error ps -> List.mem Deferred_shorter_than_6_months ps | Ok _ -> false);
  let td ?(rank = Deferred_at_zero) () = ok (Terms.make ~grace:No_grace_period ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 24.; d_penalty = true} ~deferred_rank:rank ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let t0 = ok (Terms.make ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  check "no deferred plan: a deferred purchase is refused" (match act t0 (ok (open_card t0 ~on_:jan1 ~balance:0)) (Borrow_deferred 100) with Error No_deferred_plan -> true | _ -> false);
  let t = td () in
  let d0 = fst (ok (act t (ok (open_card t ~on_:jan1 ~balance:0)) (Borrow_deferred 60000))) in
  let lot (s : state) i = Option.get (List.nth s.parts i).lot in
  check "its own balance D1, ending 6 months after the purchase (Jul 1)" ((rule t d0 1).name = "D1" && Date.compare (lot d0 1).ends_on (date 2026 7 1) = 0);
  let interest_in (s : state) = List.fold_left (fun a (st : statement) -> a + st.interest) 0 s.statements in
  (* pay each minimum on its deadline; on one day, also pay f s *)
  let rec play (s : state) until extra = if Date.compare s.today until >= 0 then s else
      let s = List.fold_left (fun s (d : due) -> if Date.compare d.deadline s.today = 0 && d.left > 0 then fst (ok (pay t ~at:noon s d.left)) else s) s s.dues in
      let s = match extra with Some (d, f) when Date.compare d s.today = 0 -> fst (ok (pay t ~at:noon s (f s))) | _ -> s in
      play (days t s 1) until extra in
  let running_to_jun30 = play d0 (date 2026 6 30) None in
  check "while it runs, interest is held, not charged" (interest_in running_to_jun30 = 0 && (lot running_to_jun30 1).built > 5000.);
  let paid_off = play d0 (date 2026 4 2) (Some (date 2026 4 1, fun s -> s.balance)) in
  let paid_later = days t paid_off 30 in
  check "held interest earns no interest itself: paid to $0 on Apr 1, nothing more builds over the next 30 days"
    ((List.nth paid_off.parts 1).amount = 0 && (lot paid_off 1).built > 0. && (lot paid_later 1).built = (lot paid_off 1).built);
  let r600 = 24. /. 100. /. 360. in
  check "while it runs, a day's held interest is on D1's own $600 only (not on what is already held)"
    (let a = days t d0 40 in let b = days t a 1 in Float.abs ((lot b 1).built -. (lot a 1).built -. 60000. *. r600) < 1e-6);
  let off_by_end = play d0 (date 2026 8 1) (Some (date 2026 6 30, fun s -> s.balance)) in
  check "paid in full by its end date: no interest charged, ever (the held interest is dropped)" (interest_in off_by_end = 0 && (lot off_by_end 1).ended);
  let one_left = play d0 (date 2026 8 1) (Some (date 2026 6 30, fun s -> s.balance - 100)) in
  check "$1 left at the end: all the held interest is charged on the next statement"
    (interest_in one_left >= int_of_float (lot running_to_jun30 1).built && (lot one_left 1).ended);
  (* where a payment goes: D1 $600 and A $200, both 24 %; the Jan 26 statement's minimum is $35 *)
  let after rank on_ x = let t = td ~rank () in let s = fst (ok (borrow t d0 20000)) in
    let s = days t s (days_between jan1 on_) in (s, List.map (fun (p : part) -> p.amount) (fst (ok (pay t ~at:noon s x))).parts) in
  let s1, z = after Deferred_at_zero (date 2026 1 27) 20000 in
  let a1 = (List.nth s1.parts 0).amount in
  let m1 = (List.hd s1.statements).minimum in
  check "the Jan 26 minimum: A's part raised to the $35 floor, plus D1's own 1% ($6): $41 (the floor only on the ordinary part)" (m1 = 4100);
  check "minimum part at 0 % (default): the $41 to D1; the excess to A first (D1 counts as 0 %, comment 53-4)"
    (List.nth z 1 = 60000 - m1 && List.nth z 0 = a1 - (20000 - m1));
  let only_d = days t d0 26 in
  check "only D1 $600 on the card: the minimum is its 1%, $6 (no floor)" ((List.hd only_d.statements).minimum = 600);
  let tw = ok (Terms.make ~grace:No_grace_period ~floor_ordinary_only:false ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 24.; d_penalty = true} ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let dw = fst (ok (act tw (ok (open_card tw ~on_:jan1 ~balance:0)) (Borrow_deferred 60000))) in
  check "floor on the whole (setting): only D1 $600 owes the $35 floor" ((List.hd (days tw dw 26).statements).minimum = 3500);
  let tg left_out = ok (Terms.make ~plans_left_out_of_grace:left_out ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 24.; d_penalty = true} ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let grace_after left_out = let t = tg left_out in
    let s = fst (ok (act t (ok (open_card t ~on_:jan1 ~balance:0)) (Borrow_deferred 60000))) in
    let s = fst (ok (borrow t s 20000)) in
    let s = days t s 26 in                                         (* Jan 26 statement; pay A's $200 and D1's $6 on Feb 2 *)
    let s = days t s 7 in let s = fst (ok (pay t ~at:noon s 20600)) in
    (days t s 20).in_grace in
  check "grace: D1 left out (default): paying A's $200 + D1's $6 keeps the grace period" (grace_after true);
  check "grace: D1 included (setting): the same payment loses it" (not (grace_after false));
  let tr = ok (Terms.make ~grace:No_grace_period ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 12.; d_penalty = false} ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let dr = fst (ok (act tr (ok (open_card tr ~on_:jan1 ~balance:0)) (Borrow_deferred 60000))) in
  check "the plan's own rate: D1 builds interest at 12%, not A's 24%" (rate_of tr dr 1 = 12.);
  check "penalty off for the plan: D1 keeps 12% when the penalty starts" (rate_of tr (days tr dr 160) 1 = 12. && (match (days tr dr 160).stage with Penalty _ -> true | _ -> false));
  (* the held interest posted at the end date: the part from earlier periods counts as balance in the minimum *)
  let end_st = List.find (fun (st : statement) -> Date.compare st.closed_on (date 2026 7 26) = 0) one_left.statements in
  check "end-date statement: over $50 of held interest posts, yet the minimum stays at the $35 floor (only this period's interest is added)"
    (end_st.interest > 5000 && end_st.minimum = 3500);
  let _, r = after Deferred_at_its_rate (date 2026 1 27) 20000 in
  check "minimum part at its rate: D1 ties with A and shares the $35 in proportion" (List.nth r 1 > 60000 - 3500 && List.nth r 1 < 60000);
  check "its last two statement periods start after the Apr 25 statement (due dates May 20 and Jun 20 are on or before Jul 1)"
    (Date.compare (lot d0 1).last_two_from (date 2026 4 25) = 0);
  let s2, l2 = after Deferred_at_zero (date 2026 4 27) 50000 in
  let s3, l3 = after Deferred_at_zero (date 2026 4 24) 50000 in
  check "in them, the excess goes to D1 first: $500 on Apr 27 all to D1, A untouched (12 CFR 1026.53(b)(1)(i))"
    (List.nth l2 1 = (List.nth s2.parts 1).amount - 50000 && List.nth l2 0 = (List.nth s2.parts 0).amount);
  check "the day before they start (Apr 24): the minimum part to D1, the excess clears A first"
    (List.nth l3 0 = 0 && List.nth l3 1 > (List.nth s3.parts 1).amount - 50000);
  (* never paid: the penalty starts Jun 6, inside the plan *)
  let np = days t (fst (ok (borrow t d0 20000))) 160 in
  check "the 60-day penalty charges the held interest and stops holding (comment 55(b)(1)-3.ii.C)"
    ((match np.stage with Penalty _ -> true | _ -> false) && not (lot np 1).holding && (lot np 1).built = 0. && (List.nth np.parts 1).accrued > 5000.);

  section "deferred interest: end dates around the due date";
  (* due the 20th, statement 25 days before (May 26 due Jun 20, Jun 25 due Jul 20, Jul 26 due Aug 20); 6-month plan at 24 %;
     a: bought Jan 10, ends Jul 10 (after the Jun 25 statement, before its Jul 20 due date)
     b: bought Jan 22, ends Jul 22 (after the Jul 20 due date, before the Jul 26 statement) *)
  let tx = ok (Terms.make ~grace:(Grace_period 1) ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 24.; d_penalty = true} ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let bought on_ = fst (ok (act tx (ok (open_card tx ~on_ ~balance:0)) (Borrow_deferred 60000))) in
  let a0 = bought (date 2026 1 10) and b0 = bought (date 2026 1 22) in
  let lotx (s : state) = Option.get (List.nth s.parts 1).lot in
  (* pay every minimum on its deadline, until a day; then optionally pay the rest *)
  let rec upto (s : state) until = if Date.compare s.today until >= 0 then s else
      let s = List.fold_left (fun s (d : due) -> if Date.compare d.deadline s.today = 0 && d.left > 0 then fst (ok (pay tx ~at:noon s d.left)) else s) s s.dues in
      upto (days tx s 1) until in
  let interest_of (s : state) = List.fold_left (fun a (st : statement) -> a + st.interest) 0 s.statements in
  check "a: ends Jul 10; the excess goes to it first from Apr 26 (the May and June periods, plus up to Jul 10: 53(b)-2)"
    (Date.compare (lotx a0).ends_on (date 2026 7 10) = 0 && Date.compare (lotx a0).last_two_from (date 2026 4 25) = 0);
  check "b: ends Jul 22; first from May 27 (the June and July periods: the Jul 20 due date is before its end)"
    (Date.compare (lotx b0).ends_on (date 2026 7 22) = 0 && Date.compare (lotx b0).last_two_from (date 2026 5 26) = 0);
  let a_jun26 = upto a0 (date 2026 6 26) and b_jun26 = upto b0 (date 2026 6 26) in
  let target (s : state) = match s.window with Some w -> w.statement | None -> -1 in
  let jun25 (s : state) = List.find (fun (st : statement) -> Date.compare st.closed_on (date 2026 6 25) = 0) s.statements in
  check "a: on the Jun 25 statement it ends before the due date, so it counts in full toward the grace amount"
    (target a_jun26 = (jun25 a_jun26).closing);
  check "b: it ends after the due date, so it is left out of the grace amount (only its share counts)"
    (target b_jun26 < (jun25 b_jun26).closing && target b_jun26 > 0);
  check "a and b: on the Jun 25 statement both are still in their plan: the minimum is their 1 % only (no floor)"
    ((jun25 a_jun26).minimum < 1000 && (jun25 b_jun26).minimum < 1000);
  let pay_off (s : state) on_ at = let s = upto s on_ in fst (ok (pay tx ~at s (List.nth s.parts 1).amount)) in
  let a_on_time = upto (pay_off a0 (date 2026 7 10) noon) (date 2026 8 1) and a_late = upto (pay_off a0 (date 2026 7 11) noon) (date 2026 8 1) in
  check "a: paid in full on its end date (Jul 10, before the cut-off): nothing charged" (interest_of a_on_time = 0);
  check "a: paid in full the day after (Jul 11): all the held interest is charged" (interest_of a_late > 4000);
  let after_cutoff = Result.get_ok (Clock.make ~hour:18 ~minute:0) in
  let b_on_time = upto (pay_off b0 (date 2026 7 22) noon) (date 2026 8 1) and b_late = upto (pay_off b0 (date 2026 7 22) after_cutoff) (date 2026 8 1) in
  check "b: paid in full on Jul 22 before the cut-off: nothing charged" (interest_of b_on_time = 0);
  check "b: paid on Jul 22 after the cut-off (counts Jul 23, too late): all the held interest is charged" (interest_of b_late > 4000);

  section "promotional purchases (level 4)";
  let pp = { p_months = 6; p_rate = 0.; p_after_rate = 24.; p_min_percent = 2.; p_penalty = true } in
  check "a promotional plan shorter than 6 months refused (12 CFR 1026.55(b)(1))"
    (match Terms.make ~promo:{ pp with p_months = 5 } ~limit:1 ~rate:24. ~due_day:(day 20) () with Error ps -> List.mem Promo_shorter_than_6_months ps | Ok _ -> false);
  check "no promotional plan: a promotional purchase is refused" (match act t0 (ok (open_card t0 ~on_:jan1 ~balance:0)) (Borrow_promo 100) with Error No_promo_plan -> true | _ -> false);
  let tp = ok (Terms.make ~promo:pp ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let p0 = fst (ok (act tp (ok (open_card tp ~on_:jan1 ~balance:0)) (Borrow_promo 50000))) in
  check "its own balance P1 at 0 %, ending Jul 1 (6 months after the purchase)"
    ((rule tp p0 1).name = "P1" && rate_of tp p0 1 = 0. && Date.compare (Option.get (List.nth p0.parts 1).lot).ends_on (date 2026 7 1) = 0);
  let rec mins (s : state) until = if Date.compare s.today until >= 0 then s else
      let s = List.fold_left (fun s (d : due) -> if Date.compare d.deadline s.today = 0 && d.left > 0 then fst (ok (pay tp ~at:noon s d.left)) else s) s s.dues in
      mins (days tp s 1) until in
  let jul1 = mins p0 (date 2026 7 1) and jul2 = mins p0 (date 2026 7 3) in
  check "during the plan, no interest at all" (List.for_all (fun (st : statement) -> st.interest = 0) jul1.statements && (List.nth jul1.parts 1).accrued = 0.);
  check "the day after its end date: 24 %, interest from that day, nothing charged back"
    (rate_of tp jul2 1 = 24. && (List.nth jul2.parts 1).accrued > 0. && (List.nth jul2.parts 1).accrued < 50.);
  check "its minimum: its own 2 % ($10 on $500), no floor (only plan balances on the card)" ((List.hd (days tp p0 26).statements).minimum = 1000);
  let pa = fst (ok (borrow tp p0 20000)) in
  let pa26 = days tp pa 26 in
  check "with A $200: A's part raised to the $35 floor + P1's $10 = $45" ((List.hd pa26.statements).minimum = 4500);
  check "grace amount: A's $200 + P1's $10 (P1 left out, its share in)" ((match pa26.window with Some w -> w.statement | None -> -1) = 21000);
  check "card fees never go into a promotional balance (at 0 % it would take them all)" (fee_part tp pa26 = 0);
  let pen = days tp pa 160 in
  check "the 60-day penalty replaces its promotional rate (1026.55(b)(4))" ((match pen.stage with Penalty _ -> true | _ -> false) && rate_of tp pen 1 = 29.99);
  let tpn = ok (Terms.make ~promo:{ pp with p_penalty = false } ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let pn = days tpn (fst (ok (borrow tpn (fst (ok (act tpn (ok (open_card tpn ~on_:jan1 ~balance:0)) (Borrow_promo 50000)))) 20000))) 160 in
  check "penalty off for the plan: P1 keeps 0 %" (rate_of tpn pn 1 = 0.);

  section "balance transfer offer (level 4)";
  let toff = { t_months = Some 6; t_rate = 0.; t_after_rate = 24.; t_min_percent = 1.; t_penalty = true; t_fee = { flat = 500; percent_of = 5.; into_first = false } } in
  check "an offer shorter than 6 months refused" (match Terms.make ~transfer_offer:{ toff with t_months = Some 5 } ~limit:1 ~rate:24. ~due_day:(day 20) () with Error ps -> List.mem Promo_shorter_than_6_months ps | Ok _ -> false);
  check "no transfer offer: refused" (match act t0 (ok (open_card t0 ~on_:jan1 ~balance:0)) (Transfer_offer 100) with Error No_transfer_offer -> true | _ -> false);
  let tt = ok (Terms.make ~transfer_offer:toff ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let t40 = days tt (ok (open_card tt ~on_:jan1 ~balance:0)) 40 in
  let tx, trows = ok (act tt t40 (Transfer_offer 100000)) in
  check "a transfer 40 days in (Feb 10): its own balance T1 at 0 %, ending Aug 10" ((rule tt tx 1).name = "T1" && rate_of tt tx 1 = 0.
    && Date.compare (Option.get (List.nth tx.parts 1).lot).ends_on (date 2026 8 10) = 0);
  check "its fee, the greater of $5 and 5 % ($50), into T1 itself" (List.exists (fun (r : Card.row) -> r.what = Transaction_fee && r.amount = 5000 && r.part = Some 1) trows && (List.nth tx.parts 1).amount = 105000);
  let tta = ok (Terms.make ~transfer_offer:{ toff with t_fee = { toff.t_fee with into_first = true } } ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let txa, _ = ok (act tta (days tta (ok (open_card tta ~on_:jan1 ~balance:0)) 40) (Transfer_offer 100000)) in
  check "the offer set to put fees into A: $50 into A, T1 $1,000" ((List.nth txa.parts 0).amount = 5000 && (List.nth txa.parts 1).amount = 100000);
  check "a transfer must fit the limit" (match act tt t40 (Transfer_offer 300000) with Error (Over_available _) -> true | _ -> false);
  let tb = ok (Terms.make ~more_balances:[ { min_percent = 1.; name = "B"; rate = 24.; grace = false; cap = None; fee = Some { flat = 500; percent_of = 5.; into_first = false }; penalty = true; offer = None } ] ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let tn = ok (Terms.make ~transfer_offer:{ toff with t_months = None; t_after_rate = 26.99 } ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let txn, nrows = ok (act tn (days tn (ok (open_card tn ~on_:jan1 ~balance:0)) 40) (Transfer_offer 100000)) in
  check "no offer: a transfer is still its own balance T1, at the transfer rate (26.99 %) from the transfer day, no end date"
    ((rule tn txn 1).name = "T1" && rate_of tn txn 1 = 26.99 && (Option.get (List.nth txn.parts 1).lot).ended);
  check "no offer: its fee ($50) into T1" (List.exists (fun (r : Card.row) -> r.what = Transaction_fee && r.amount = 5000 && r.part = Some 1) nrows);
  let stn = List.hd (days tn txn 20).statements in
  check "no offer: T1 is ordinary from the start: interest on it on the first statement, and no end date shown"
    ((List.nth stn.parts 1).part_interest > 0 && end_of tn (days tn txn 20) 1 = None);
  check "a custom extra balance takes a transfer too (borrow into it, here day 100)"
    (match borrow_in tb (days tb (ok (open_card tb ~on_:jan1 ~balance:0)) 100) 1 50000 with Ok (s, _) -> (List.nth s.parts 1).amount = 52500 | Error _ -> false);

  section "several plans of each kind";
  let tm = ok (Terms.make ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 24.; d_penalty = true }
      ~more_deferred:[ { d_months = 12; d_min_percent = 3.5; d_rate = 24.; d_penalty = true } ]
      ~promo:{ p_months = 6; p_rate = 0.; p_after_rate = 24.; p_min_percent = 1.; p_penalty = true }
      ~more_promo:[ { p_months = 18; p_rate = 9.99; p_after_rate = 24.; p_min_percent = 2.; p_penalty = true } ] ~limit:500000 ~rate:24. ~due_day:(day 20) ()) in
  let m0 = ok (open_card tm ~on_:jan1 ~balance:0) in
  let m1 = fst (ok (act tm m0 (Under_plan (Deferred_purchase, 1, 60000)))) in
  let m2 = fst (ok (act tm m1 (Under_plan (Deferred_purchase, 0, 30000)))) in
  let m3 = fst (ok (act tm m2 (Under_plan (Promo_purchase, 1, 50000)))) in
  let lotm (s : state) i = Option.get (List.nth s.parts i).lot in
  check "a 12-month deferred purchase: D1 ends Jan 1, 2027; a 6-month one: D2 ends Jul 1" (Date.compare (lotm m3 1).ends_on (date 2027 1 1) = 0 && Date.compare (lotm m3 2).ends_on (date 2026 7 1) = 0
    && (rule tm m3 1).name = "D1" && (rule tm m3 2).name = "D2");
  check "each takes its own plan's percent: D1 3.5 %, D2 1 %" ((rule tm m3 1).min_percent = 3.5 && (rule tm m3 2).min_percent = 1.);
  check "an 18-month promotional purchase at 9.99 %: P1, its own rate and end" ((rule tm m3 3).name = "P1" && rate_of tm m3 3 = 9.99 && Date.compare (lotm m3 3).ends_on (date 2027 7 1) = 0);
  check "a plan that doesn't exist is refused" (match act tm m0 (Under_plan (Promo_purchase, 2, 100)) with Error No_promo_plan -> true | _ -> false);
  let st26 = List.hd (days tm m3 26).statements in
  check "the Jan 26 minimum: D1 3.5 % of $600 ($21) + D2 1 % of $300 ($3) + P1 2 % of $500 ($10) + P1's 9.99 % interest, to the cent (no floor: only plan balances)"
    (st26.minimum = 3400 + st26.interest && st26.interest > 0);

  section "story: a promotional purchase through a penalty and back";
  (* A $200 and P1 $600 (0 % for 12 months, then 24 %) on Jan 1; nothing paid until Jun 7; then every minimum on time *)
  let ts = ok (Terms.make ~promo:{ p_months = 12; p_rate = 0.; p_after_rate = 24.; p_min_percent = 1.; p_penalty = true } ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let rec walk (s : state) until pays acc = if Date.compare s.today until >= 0 then (s, acc) else
      let s', rows, _, _ = run_day ts s (pays s) in walk s' until pays (acc @ rows) in
  let nothing _ = [] in
  let on_time (s : state) = List.filter_map (fun (d : due) -> if Date.compare d.deadline s.today = 0 && d.left > 0 then Some (Pay (d.left, noon)) else None) s.dues in
  let q0 = ok (open_card ts ~on_:jan1 ~balance:0) in
  let q0 = fst (ok (borrow ts q0 20000)) in
  let q0 = fst (ok (act ts q0 (Borrow_promo 60000))) in
  let s_feb22, rows1 = walk q0 (date 2026 2 22) nothing [] in
  check "1. the Feb 20 minimum missed: a $30 late fee on Feb 21, into A (not P1)"
    (List.exists (fun (r : Card.row) -> r.what = Late_fee && r.part = Some 0 && r.amount = 3000 && Date.compare r.on_ (date 2026 2 21) = 0) rows1);
  let s_apr21, _ = walk s_feb22 (date 2026 4 21) nothing [] in
  let s_apr22, _ = walk s_apr21 (date 2026 4 22) nothing [] in
  check "2. no notice on day 60 (Apr 21); notice on day 61 (Apr 22), the penalty from Jun 6 (45 days)"
    (s_apr21.stage = Normal && (match s_apr22.stage with Notice_given d -> Date.compare d (date 2026 6 6) = 0 | _ -> false));
  check "   until then P1 stays at 0 % and builds no interest" (rate_of ts s_apr22 1 = 0. && (List.nth s_apr22.parts 1).accrued = 0.);
  let s_jun6, _ = walk s_apr22 (date 2026 6 6) nothing [] in
  check "3. Jun 6: the penalty rate 29.99 % on A and on P1" ((match s_jun6.stage with Penalty _ -> true | _ -> false) && rate_of ts s_jun6 0 = 29.99 && rate_of ts s_jun6 1 = 29.99);
  let catch_up (s : state) = if Date.compare s.today (date 2026 6 7) = 0 then [ Pay (List.fold_left (fun a (d : due) -> a + d.left) 0 s.dues, noon) ] else on_time s in
  let s_jun26, _ = walk s_jun6 (date 2026 6 26) catch_up [] in
  let jun25 = List.hd s_jun26.statements in
  check "4. the Jun 25 statement charges P1 penalty interest (and A's, on its fees too)"
    ((List.nth jun25.parts 1).part_interest > 0 && (List.nth jun25.parts 0).part_interest > 0);
  let s_jul27, _ = walk s_jun26 (date 2026 7 27) on_time [] in
  let jul26 = List.hd s_jul27.statements in
  check "5. the Jul 26 minimum includes P1's interest on top of A's $35 floor part"
    (jul26.minimum >= 3500 + (List.nth jul26.parts 1).part_interest);
  let s_nov28, _ = walk s_jul27 (date 2026 11 28) on_time [] in
  check "6. six on-time minimums (Jun 20 - Nov 20): normal again from Nov 27, P1 back at 0 % (its months not up)"
    (s_nov28.stage = Normal && rate_of ts s_nov28 1 = 0. && rate_of ts s_nov28 0 = 24.);
  let s_dec27, _ = walk s_nov28 (date 2026 12 27) on_time [] in
  check "7. the Dec 26 statement charges P1 no interest" ((List.nth (List.hd s_dec27.statements).parts 1).part_interest = 0);
  let s_jan2, _ = walk s_dec27 (date 2027 1 2) on_time [] in
  let s_jan4, _ = walk s_jan2 (date 2027 1 4) on_time [] in
  check "8. Jan 1, 2027 its plan ends: from Jan 2 an ordinary balance at 24 %, charged interest every day (no grace)"
    ((Option.get (List.nth s_jan2.parts 1).lot).ended && rate_of ts s_jan2 1 = 24. && (List.nth s_jan4.parts 1).accrued > (List.nth s_jan2.parts 1).accrued);

  section "story: pays in full every month";
  let tf = ok (Terms.make ~promo:{ p_months = 6; p_rate = 0.; p_after_rate = 24.; p_min_percent = 1.; p_penalty = true } ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let rec cycle (s : state) n = if n = 0 then s else
      let buys = if s.today.Date.day = 5 then [ Borrow 10000 ] else [] in
      let pays = match s.window with Some w when Date.compare w.deadline s.today = 0 && s.balance > 0 -> [ Pay (s.balance, noon) ] | _ -> [] in
      let s', _, _, _ = run_day tf s (buys @ pays) in cycle s' (n - 1) in
  let two_years = cycle (ok (open_card tf ~on_:jan1 ~balance:0)) 730 in
  check "buys $100 on the 5th, pays every statement in full: two years, no interest, no fees, still in grace"
    (List.for_all (fun (st : statement) -> st.interest = 0 && st.late_fees = 0) two_years.statements && two_years.in_grace);

  section "charge-off";
  let t = terms 100000 24. in
  let never = fst (ok (borrow t (s0 ~t 0) 50000)) in
  let on d = days t never (days_between jan1 d) in
  check "first minimum due Feb 20, never paid: 180 days past due on Aug 19" (days_between (date 2026 2 20) (date 2026 8 19) = 180);
  check "still open through Aug 31 (charged off at the end of that month)" ((on (date 2026 8 31)).charged_off = None);
  let sep1 = on (date 2026 9 1) in
  check "charged off on Aug 31" (sep1.charged_off = Some (date 2026 8 31));
  check "after charge-off: borrowing refused" (borrow t sep1 100 |> fun _ -> act t sep1 (Borrow 100) = Error Charged_off);
  check "after charge-off: paying refused (collected outside the card)" (act t sep1 (Pay (100, noon)) = Error Charged_off);
  check "after charge-off: nothing more happens (no interest, statements or fees)" (days t sep1 60 = sep1);
  check "the debt is still owed: balance kept" (sep1.balance > 50000);
  (* the Feb 20 minimum paid late on Mar 2: the oldest unpaid becomes the Mar 20 one, 180 days on Sep 16, charged off Sep 30 *)
  let feb = on (date 2026 3 2) in
  let paid = fst (ok (pay t ~at:noon feb (List.hd feb.dues).left)) in
  let at d = days t paid (days_between (date 2026 3 2) d) in
  check "partial catch-up moves the clock to the next unpaid amount: open on Sep 30" ((at (date 2026 9 30)).charged_off = None);
  check "charged off on Sep 30" ((at (date 2026 10 1)).charged_off = Some (date 2026 9 30));
  (* paying the oldest amount on the last day, before the cut-off, avoids it that month; after the cut-off is too late *)
  let aug31 = on (date 2026 8 31) in
  let oldest = (List.hd aug31.dues).left in
  check "paid before the cut-off on Aug 31: not charged off that day"
    ((days t (fst (ok (pay t ~at:noon aug31 oldest))) 1).charged_off = None);
  check "paid after the cut-off on Aug 31: charged off (the payment still posts)"
    (let s = days t (fst (ok (pay t ~at:(Result.get_ok (Clock.make ~hour:18 ~minute:0)) aug31 oldest))) 1 in
     s.charged_off = Some (date 2026 8 31) && s.balance < aug31.balance);
  section "invariants (second check over a run)";
  let script = [ [ Borrow 50000 ]; []; [ Pay (2000, noon); Borrow 30000 ] ] @ List.init 30 (fun _ -> []) @ [ [ Pay (90000, noon) ] ]
               @ List.init 20 (fun _ -> []) @ [ [ Borrow 5000 ] ] @ List.init 40 (fun _ -> []) in
  let st0 = s0 0 in
  let final, rows = List.fold_left (fun (s, rows) acts -> let s', r, _, _ = run_day t s acts in (s', rows @ r)) (st0, []) script in
  check "three statements in the run" (List.length final.statements = 3);
  let found = Invariants.check t ~start:st0 ~rows ~final in
  List.iter (fun i -> print_endline ("  broken: " ^ Invariants.says i)) found;
  check "all hold on a normal run" (found = []);
  let fails i ~rows ~final = List.mem i (Invariants.check t ~start:st0 ~rows ~final) in
  let first_purchase = List.find (fun (r : row) -> r.what = Borrowed) rows in
  let rows_without x = List.filter (fun r -> r != x) rows in
  check "Balance_adds_up catches a missing row" (fails Invariants.Balance_adds_up ~rows:(rows_without first_purchase) ~final);
  check "Statement_matches_rows catches a missing row" (fails Invariants.Statement_matches_rows ~rows:(rows_without first_purchase) ~final);
  let shifted = ok (State.update t final ~statements:(match final.statements with
    | x :: tl -> ok (Statement.make ~from_:x.from_ ~closed_on:x.closed_on ~opening:(x.opening + 1) ~purchases:x.purchases ~payments:x.payments
                       ~interest:x.interest ~late_fees:x.late_fees ~annual_fees:x.annual_fees ~transaction_fees:x.transaction_fees ~closing:(x.closing + 1) ~due:x.due ~past_due:x.past_due ~minimum:x.minimum ~interest_year:x.interest_year ~fees_year:x.fees_year
                       ~parts:(List.mapi (fun i p -> if i > 0 then p else { p with part_closing = p.part_closing + max 0 (x.closing + 1) - max 0 x.closing }) x.parts)) :: tl | [] -> []) ()) in
  check "Statements_follow_on catches a statement that doesn't open with the last closing" (fails Invariants.Statements_follow_on ~rows ~final:shifted);
  let extra = ok (Row.make ~on_:(date 2026 3 31) ~what:Interest ~amount:1 ~balance_after:final.balance ()) in
  check "Interest_only_on_statement_days catches interest on another day" (fails Invariants.Interest_only_on_statement_days ~rows:(rows @ [ extra ]) ~final);
  let big = ok (Row.make ~on_:jan1 ~what:Borrowed ~amount:100001 ~balance_after:100001 ()) in
  check "Borrowing_within_limit catches a purchase past the limit" (fails Invariants.Borrowing_within_limit ~rows:[ big ] ~final:st0);
  let fee_on d amt = ok (Row.make ~on_:d ~what:Late_fee ~amount:amt ~balance_after:final.balance ()) in
  let st_first = List.hd (List.rev final.statements) in
  let after_deadline = Date.next (next_business_day st_first.due) in
  check "Late_fee_within_caps catches a fee above the safe harbor" (fails Invariants.Late_fee_within_caps ~rows:(rows @ [ fee_on after_deadline 4101 ]) ~final);
  check "Late_fee_within_caps catches a fee above the statement's minimum" (fails Invariants.Late_fee_within_caps ~rows:(rows @ [ fee_on after_deadline (st_first.minimum + 1) ]) ~final);
  check "Late_fee_only_after_a_missed_deadline catches a fee on another day" (fails Invariants.Late_fee_only_after_a_missed_deadline ~rows:(rows @ [ fee_on (date 2026 3 3) 100 ]) ~final);
  check "Rows_in_date_order catches rows out of order" (fails Invariants.Rows_in_date_order ~rows:(List.rev rows) ~final);

  section "the minimum and fees";
  let taf = ok (Terms.make ~annual_fee:10000 ~limit:100000 ~rate:24. ~due_day:(day 20) ()) in
  let saf = List.hd (days taf (ok (open_card taf ~on_:jan1 ~balance:0)) 26).statements in
  check "a $100 annual fee alone: it counts through the 1 % ($1), so the $35 floor applies (not the whole $100)"
    (saf.annual_fees = 10000 && saf.closing = 10000 && saf.minimum = 3500);
  let tcf = ok (Terms.make ~more_balances:[ { min_percent = 1.; name = "B"; rate = 28.; grace = false; cap = None; fee = Some { flat = 1000; percent_of = 5.; into_first = false }; penalty = true; offer = None } ] ~minimum:{ default_minimum with floor = 0 } ~limit:500000 ~rate:24. ~due_day:(day 20) ()) in
  let scf = List.hd (days tcf (fst (ok (borrow_in tcf (ok (open_card tcf ~on_:jan1 ~balance:0)) 1 300000))) 26).statements in
  check "a transaction fee ($150 on a $3,000 cash advance) stays in the base: 1 % of $3,150 + interest, nothing added in full"
    (scf.transaction_fees = 15000 && scf.minimum = 3150 + scf.interest);
  (* a late fee paid before the statement is not added again (only the unpaid part comes out of the base and is added in full) *)
  let tlf = ok (Terms.make ~grace:No_grace_period ~minimum:{ default_minimum with floor = 0 } ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let l0 = fst (ok (borrow tlf (ok (open_card tlf ~on_:jan1 ~balance:0)) 50000)) in
  let l1 = days tlf l0 51 in   (* Jan 26 statement, its minimum unpaid by Feb 20: late fee on Feb 21 *)
  let lfee = List.exists (fun (d : due) -> d.left > 0) l1.dues && l1.period_late_fees > 0 in
  let l2 = fst (ok (pay tlf ~at:noon l1 (l1.balance - 10000))) in   (* pays all but $100: the fee and interest clear first *)
  let l3 = days tlf l2 7 in
  let st = List.hd l3.statements in
  check "a late fee paid before the statement: the minimum takes 1 % of what is still owed plus the new interest, not the fee again"
    (lfee && st.late_fees > 0 && st.minimum = 100 * 1 + st.interest);
  section "the minimum, to the cent";
  let tro = ok (Terms.make ~promo:{ p_months = 12; p_rate = 0.; p_after_rate = 24.; p_min_percent = 1.; p_penalty = true } ~limit:600000 ~rate:24. ~due_day:(day 20) ()) in
  let ro = fst (ok (act tro (fst (ok (borrow tro (ok (open_card tro ~on_:jan1 ~balance:0)) 403000))) (Borrow_promo 63000))) in
  let sto = List.hd (days tro ro 26).statements in
  check "A 1 % of $4,030 = $40.30 (above the $35 floor) + P1 1 % of $630 = $6.30: $46.60, to the cent"
    (sto.interest = 0 && sto.minimum = 4660);
  let tdg = ok (Terms.make ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 24.; d_penalty = true } ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let gd = days tdg (fst (ok (act tdg (ok (open_card tdg ~on_:jan1 ~balance:0)) (Borrow_deferred 63000)))) 26 in
  let gst = List.hd gd.statements in
  check "the grace amount with only a deferred balance: its share, 1 % of $630 = $6.30, the same as the minimum, to the cent"
    (gst.minimum = 630 && (match gd.window with Some w -> w.statement = 630 | None -> false));
  section "a credit and the interest charged at the statement";
  (* run day by day to [until]; on a deadline day, when [paying s], pay everything due (late amounts too) *)
  let rec go t (s : state) ~until ~paying = if Date.compare s.today until >= 0 then s else
      let all = List.fold_left (fun a (d : due) -> a + d.left) 0 s.dues in
      let pays = if paying s && all > 0 && List.exists (fun (d : due) -> Date.compare d.deadline s.today = 0) s.dues then [ Pay (all, noon) ] else [] in
      let s', _, _, _ = run_day t s pays in go t s' ~until ~paying in
  let always _ = true in
  (* held deferred interest is not owed: a credit never pays it *)
  let tdc = ok (Terms.make ~grace:No_grace_period ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 24.; d_penalty = true } ~limit:200000 ~rate:24. ~due_day:(day 20) ()) in
  let h1 = days tdc (fst (ok (act tdc (ok (open_card tdc ~on_:jan1 ~balance:0)) (Borrow_deferred 60000)))) 10 in
  let h3 = days tdc (fst (ok (pay tdc ~at:noon h1 (h1.balance + 500)))) 20 in
  check "held deferred interest stays out: the Jan 26 statement charges none of it, the $5 credit is untouched, the interest is still held"
    (List.length h3.statements = 1 && (List.hd h3.statements).interest = 0 && h3.balance = -500 && (Option.get (List.nth h3.parts 1).lot).built > 0.);
  (* deferred interest posted at the end date is ranked by D1's rate on the statement day (30 %), ahead of A (20 %) *)
  let tdr = ok (Terms.make ~grace:No_grace_period ~penalty_rate:None ~deferred:{ d_months = 6; d_min_percent = 1.; d_rate = 30.; d_penalty = true } ~limit:500000 ~rate:20. ~due_day:(day 20) ()) in
  let r0 = fst (ok (borrow tdr (fst (ok (act tdr (ok (open_card tdr ~on_:jan1 ~balance:0)) (Borrow_deferred 60000)))) 50000)) in
  let r1 = go tdr r0 ~until:(date 2026 7 2) ~paying:always in
  let r2 = go tdr (fst (ok (pay tdr ~at:noon r1 (r1.balance + 300)))) ~until:(date 2026 7 27) ~paying:always in
  let st = List.hd r2.statements and amt i = (List.nth r2.parts i).amount in
  let pi i = (List.nth st.parts i).part_interest in
  check "D1 not paid by Jul 1: its held interest posts on the Jul 26 statement, and a $3 credit pays D1's interest (30 %) before A's (20 %)"
    (Date.compare st.closed_on (date 2026 7 26) = 0 && pi 1 > 300 && pi 0 > 0 && amt 1 = pi 1 - 300 && amt 0 = pi 0);
  (* the rate on the statement day decides, not the rate the interest was built at: P1 built interest at the penalty rate,
     the penalty ended 10 days before the statement (review), P1 is back to 0 %, A back to 20 %: the credit pays A first *)
  let tpr = ok (Terms.make ~grace:No_grace_period ~review_return:(Days_after_review 10)
      ~promo:{ p_months = 24; p_rate = 0.; p_after_rate = 25.; p_min_percent = 1.; p_penalty = true } ~limit:500000 ~rate:20. ~due_day:(day 20) ()) in
  let q0 = fst (ok (borrow tpr (fst (ok (act tpr (ok (open_card tpr ~on_:jan1 ~balance:0)) (Borrow_promo 100000)))) 50000)) in
  let q1 = go tpr q0 ~until:(date 2026 4 25) ~paying:(fun _ -> false) in
  (* the July minimum paid a month late (not 60 days): the six-payment path closes, the review still finds it clean *)
  let skip_july (s : state) = s.today.Date.month <> Jul in
  let q2 = fst (ok (pay tpr ~at:noon q1 (List.fold_left (fun a (d : due) -> a + d.left) 0 q1.dues))) in
  let rec until_normal (s : state) = match s.stage with Normal when Date.compare s.today (date 2026 6 1) > 0 -> s
    | _ -> until_normal (go tpr s ~until:(Date.next s.today) ~paying:skip_july) in
  let q3 = until_normal q2 in
  let close = q3.next_close in
  let q4 = go tpr q3 ~until:(add_days close (-1)) ~paying:always in
  let q5 = go tpr (fst (ok (pay tpr ~at:noon q4 (q4.balance + 100)))) ~until:(Date.next close) ~paying:always in
  let st = List.hd q5.statements and amt i = (List.nth q5.parts i).amount in
  let pi i = (List.nth st.parts i).part_interest in
  check "after the penalty ends mid-cycle, a $1 credit pays A's interest (20 % on the statement day) before P1's (0 % on the statement day), though P1's was built at the penalty rate"
    (Date.compare st.closed_on close = 0 && rate_of tpr q4 1 = 0. && pi 1 > 0 && pi 0 > 100 && amt 0 = pi 0 - 100 && amt 1 = pi 1);
  section "repayment disclosures (1026.7(b)(12)): the card run forward";
  let rp ?(pct = 1.) ?(af = 0) rate bal =
    let t = ok (Terms.make ~annual_fee:af ~limit:1000000 ~rate ~due_day:(day 20) ~minimum:{ default_minimum with percent = pct } ()) in
    let rec close s = let s', _, _, st = run_day t s [] in if st = None then close s' else s' in
    let s = close (ok (open_card t ~on_:jan1 ~balance:bal)) in (List.hd s.State.statements, repayment t s) in
  let x, r = rp 24. 100000 in
  check "$1,000 at 24%: paid off by the minimum in more than 3 years; it costs more than the balance; the 3-year payment is at least the minimum and costs less"
    (match r with Some { months = Some n; total; three = Some (p, tot3) } -> n > 36 && total > x.closing && p >= x.minimum && tot3 < total && tot3 <= 36 * p && tot3 > 35 * p - p | _ -> false);
  check "... shown as years, rounded to the nearest (46 payments: 4 years); under 2 years in months" (shown_years 46 = 4 && shown_years 41 = 3 && shown_years 42 = 4);
  check "$1,000 at 0%: paid off in under 3 years, so no 3-year row" (match snd (rp 0. 100000) with Some { months = Some n; three = None; _ } -> n <= 36 | _ -> false);
  check "a minimum of only the interest (percent 0) never pays it off" (match snd (rp ~pct:0. 24. 500000) with Some { months = None; three = Some _; _ } -> true | _ -> false);
  check "a $550 annual fee on $2,000 is never paid off by the minimum" (match snd (rp ~af:55000 24. 200000) with Some { months = None; _ } -> true | _ -> false);
  check "a minimum that pays the whole balance: no box (1026.7(b)(12)(v)(C))" (snd (rp 24. 3000) = None);

  Printf.printf "%d passed, %d failed\n" !passed !failed;
  if !failed > 0 then exit 1
