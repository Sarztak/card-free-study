(* One fixed scenario printed as rows and statements. The game's engine prints the same scenario (card/game/scenario.js);
   run_tests.sh compares the two outputs line by line, so the game and the model can't drift apart. *)
open Calendar
open Card
open Card.Statement
open Card.State
open Card.Row
open Rules

let money c = Printf.sprintf "%s%d.%02d" (if c < 0 then "-" else "") (abs c / 100) (abs c mod 100)
let name = function Borrowed -> "borrowed" | Paid -> "paid" | Interest -> "interest" | Late_fee -> "late fee" | Annual_fee -> "annual fee" | Transaction_fee -> "fee"

let ok = function Ok x -> x | Error _ -> failwith "bad scenario"
let run ?(balance = 12345) label t script =
  Printf.printf "== %s\n" label;
  ignore (List.fold_left (fun s acts ->
    let s', rows, refused, st = run_day t s acts in
    let multi = List.length s'.parts > 1 in
    let nm i = (rule t s' i).name in
    List.iter (fun r -> Printf.printf "%s  %-9s %10s  balance %10s%s\n" (Date.to_string r.on_) (name r.what) (money r.amount) (money r.balance_after)
      (match r.part with Some i when multi -> " in " ^ nm i | _ -> "")) rows;
    List.iter (fun (_, why) -> Printf.printf "%s  refused   %s\n" (Date.to_string s.today) (match why with
      | Amount_not_above_zero -> "amount not above zero" | Over_available m -> "over available " ^ money m
      | Over_credit_cap m -> "over credit cap " ^ money m | Charged_off -> "charged off" | No_such_balance -> "no such balance" | No_deferred_plan -> "no deferred plan" | No_promo_plan -> "no promotional plan" | No_transfer_offer -> "no transfer offer")) refused;
    Option.iter (fun x -> Printf.printf "statement %s..%s  opening %s  purchases %s  payments %s  interest %s  late fees %s  annual fee %s%s  closing %s  due %s  past due %s  minimum %s  year: interest %s fees %s\n"
      (Date.to_string x.from_) (Date.to_string x.closed_on) (money x.opening) (money x.purchases) (money x.payments)
      (money x.interest) (money x.late_fees) (money x.annual_fees) (if x.transaction_fees > 0 then "  fees " ^ money x.transaction_fees else "") (money x.closing) (Date.to_string x.due) (money x.past_due) (money x.minimum) (money x.interest_year) (money x.fees_year)) st;
    Option.iter (fun (x : statement) -> let l = List.concat (List.mapi (fun i (p : statement_part) -> List.map (fun (r, a) -> Printf.sprintf "%s %.2f%% %s" (nm i) r (money a)) p.part_subject) x.parts) in
      Printf.printf "  subject to interest: %s\n" (if l = [] then "none" else String.concat ", " l)) st;
    if multi then Option.iter (fun (x : statement) -> List.iteri (fun i (p : statement_part) -> Printf.printf "  %s: purchases %s  interest %s  closing %s%s%s\n"
      (nm i) (money p.part_purchases) (money p.part_interest) (money p.part_closing)
      ((match p.part_pay_by with Some d -> "  pay by " ^ Date.to_string d | None -> "") ^ Printf.sprintf "  rate %.2f%%" p.part_rate)
      (match (List.nth s'.parts i).lot with
       | Some l when l.deferred -> Printf.sprintf "  held %s ends %s%s%s" (money (int_of_float (Float.round l.built))) (Date.to_string l.ends_on)
         (if l.holding then "" else " charging") (if l.ended then " ended" else "")
       | Some l -> Printf.sprintf "  promo ends %s%s" (Date.to_string l.ends_on) (if l.ended then " ended" else "") | None -> "")) x.parts) st;
    if s'.stage <> s.stage then Printf.printf "%s  rate stage %s\n" (Date.to_string s'.today) (match s'.stage with
      | Normal -> "normal" | Notice_given d -> "notice, penalty from " ^ Date.to_string d
      | Penalty p -> Printf.sprintf "penalty since %s, on time %d%s, next review %s, %s%s" (Date.to_string p.since) p.on_time
          (if p.streak_alive then "" else " (streak broken)") (Date.to_string p.next_review) (if p.clean then "clean" else "not clean")
          (match p.lower_on with Some d -> ", returns " ^ Date.to_string d | None -> ""));
    (match s.charged_off, s'.charged_off with None, Some d -> Printf.printf "%s  charged off, %s still owed\n" (Date.to_string d) (money s'.balance) | _ -> ());
    s') (ok (open_card t ~on_:(date 2026 1 14) ~balance)) script)

let day n = Option.get (Day_of_month.day n)
let empty n = List.init n (fun _ -> [])
let script = [ [ Borrow 50000 ] ] @ empty 9 @ [ [ Pay (20000, noon); Borrow 60000 ] ] @ empty 19
             @ [ [ Borrow 5000; Pay (100000, noon) ] ] @ empty 5 @ [ [ Pay (0, noon); Borrow 120000; Borrow 9000 ] ] @ empty 30 @ [ [ Pay (1500, noon) ] ] @ empty 9 @ [ [ Pay (700, five_pm) ] ] @ empty 150 @ [ [ Pay (150000, noon) ] ] @ empty 200

let () =
  run "default terms (360, compounded, due 20th, statement 25 days before)" (ok (Terms.make ~limit:100000 ~rate:29.99 ~due_day:(day 20) ())) script;
  run "365, not compounded, due last day, statement fixed on the 3rd, minimum interest $2, credit cap $500, annual fee $95, late fees $25/$35, penalty 35%, minimum $25 / 2% of whole balance / to the cent / over-limit added"
    (ok (Terms.make ~day_basis:Days_365 ~compounding:Not_compounded ~statement_rule:(Fixed_day (day 3)) ~minimum_interest:200 ~credit_cap:(Some 50000) ~annual_fee:9500 ~late_fee_first:2500 ~late_fee_repeat:3500 ~penalty_rate:(Some 35.)
       ~minimum:{ floor = 2500; percent = 2.; base = Whole_balance; add_over_limit = true } ~limit:100000 ~rate:29.99 ~due_day:Day_of_month.last_day ())) script

(* Never paid: charged off at the end of the month the first minimum is 180 days past due. *)
let () = run "default terms, never paid" (ok (Terms.make ~limit:100000 ~rate:29.99 ~due_day:(day 20) ())) ([ [ Borrow 50000 ] ] @ empty 300 @ [ [ Borrow 100; Pay (100, noon) ] ] @ empty 5)

(* Grace period: starts at $0; Jan statement paid in full (the Feb 1 purchase stays interest-free), Feb statement only
   partly (grace lost), Mar statement paid with room to spare (back in grace). And the same without a grace period. *)
let grace_script = [ [ Borrow 50000 ] ] @ empty 9 @ [ [ Borrow 5000 ] ] @ empty 7 @ [ [ Borrow 3000 ] ] @ empty 8 @ [ [ Pay (55000, noon) ] ]
                   @ empty 18 @ [ [ Borrow 20000 ] ] @ empty 8 @ [ [ Pay (2000, noon) ] ] @ empty 30 @ [ [ Pay (100000, noon) ] ] @ empty 60
let () =
  run ~balance:0 "grace period (back after 1)" (ok (Terms.make ~limit:100000 ~rate:29.99 ~due_day:(day 20) ())) grace_script;
  run ~balance:0 "grace period (back after 2)" (ok (Terms.make ~grace:(Grace_period 2) ~limit:100000 ~rate:29.99 ~due_day:(day 20) ())) grace_script;
  run ~balance:0 "no grace period" (ok (Terms.make ~grace:No_grace_period ~limit:100000 ~rate:29.99 ~due_day:(day 20) ())) grace_script

(* Two balances: A 18% and B 28% (B without a grace period, cap $500); purchases into both; payments under, at and above
   the minimum; equal-rate split checked in the tests. *)
let two_script = [ [ Borrow 40000; Borrow_in (1, 20000) ] ] @ empty 9 @ [ [ Borrow_in (1, 40000) ] ] @ empty 20 @ [ [ Pay (2000, noon) ] ]
                 @ empty 10 @ [ [ Pay (15000, noon); Borrow 10000 ] ] @ empty 30 @ [ [ Pay (60000, noon) ] ] @ empty 40 @ [ [ Pay (100000, noon) ] ] @ empty 30
let () =
  List.iter (fun (label, grace) ->
    run ~balance:0 label (ok (Terms.make ~grace ~annual_fee:5000 ~more_balances:[ { min_percent = 1.; name = "B"; rate = 28.; grace = false; cap = Some 50000; fee = Some { flat = 1000; percent_of = 5.; into_first = false }; penalty = true; offer = None } ] ~limit:100000 ~rate:18. ~due_day:(day 20) ())) two_script)
    [ ("two balances, grace period", Grace_period 1); ("two balances, no grace period", No_grace_period) ];
  (* a $5 credit and the interest built before it: the statement's interest paid from the credit, highest rate first *)
  run ~balance:0 "a credit pays the statement's interest, highest rate first"
    (ok (Terms.make ~grace:No_grace_period ~more_balances:[ { min_percent = 1.; name = "B"; rate = 30.; grace = false; cap = None; fee = None; penalty = true; offer = None } ] ~limit:200000 ~rate:20. ~due_day:(day 20) ()))
    ([ [ Borrow 50000; Borrow_in (1, 50000) ] ] @ empty 9 @ [ [ Pay (100500, noon) ] ] @ empty 40)

(* Settings: the minimum in proportion, payments judged on the statement first, A at 0% for 6 months, B not subject to the
   penalty, B's fee into A; and the minimum to the highest rate. *)
let () =
  List.iter (fun (label, minimum_to, judged_on) ->
    run ~balance:0 label (ok (Terms.make ~minimum_to ~judged_on ~first_offer:{ offer_rate = 0.; months = 6 } ~annual_fee:5000
      ~more_balances:[ { min_percent = 1.; name = "B"; rate = 28.; grace = false; cap = Some 50000; fee = Some { flat = 1000; percent_of = 5.; into_first = true }; penalty = false; offer = None } ]
      ~limit:100000 ~rate:18. ~due_day:(day 20) ())) two_script)
    [ ("settings: minimum in proportion, statement first, offer", In_proportion, Statement_first); ("settings: minimum to the highest rate", Highest_rate_first, Payment_day) ]

(* Each balance its own minimum percent (A 1 %, B 3.5 %, C 2 %); A and B both at 0 % (offers of 6 and 12 months), C at 18 %
   with no offer; equal rates shared in proportion, or the soonest end date first. *)
let three_script = [ [ Borrow 30000; Borrow_in (1, 30000); Borrow_in (2, 30000) ] ] @ empty 30 @ [ [ Pay (5000, noon) ] ] @ empty 30
                   @ [ [ Pay (20000, noon) ] ] @ empty 30 @ [ [ Pay (40000, noon) ] ] @ empty 120 @ [ [ Pay (3000, noon) ] ] @ empty 90
let () =
  List.iter (fun (label, equal_rates) ->
    run ~balance:0 label (ok (Terms.make ~equal_rates ~first_offer:{ offer_rate = 0.; months = 6 }
      ~more_balances:[ { min_percent = 3.5; name = "B"; rate = 18.; grace = true; cap = None; fee = None; penalty = true; offer = Some { offer_rate = 0.; months = 12 } };
                       { min_percent = 2.; name = "C"; rate = 18.; grace = true; cap = None; fee = None; penalty = true; offer = None } ]
      ~limit:200000 ~rate:18. ~due_day:(day 20) ())) three_script)
    [ ("percents per balance, equal rates in proportion", Share_in_proportion); ("percents per balance, soonest end date first", Soonest_end_first) ]

(* Deferred interest: D1 $600 on the opening day and D2 $300 forty days later (6 months, 1 %), $200 into A; paying $100 or
   $200 a month; the minimum part at 0 % or at the balance's rate; late and then paid (18 months, 3.5 %); no plan. *)
let monthly x n = List.concat (List.init n (fun _ -> empty 29 @ [ [ Pay (x, noon) ] ]))
let def_script x = [ [ Borrow_deferred 60000; Borrow 20000 ] ] @ empty 40 @ [ [ Borrow_deferred 30000 ] ] @ monthly x 9 @ empty 40
let plan ?(rate = 24.) ?(pen = true) months pct = { d_months = months; d_min_percent = pct; d_rate = rate; d_penalty = pen }
let () =
  List.iter (fun (label, x, deferred_rank, d, left_out, ord) ->
    run ~balance:0 label (ok (Terms.make ~deferred:d ~deferred_rank ~plans_left_out_of_grace:left_out ~floor_ordinary_only:ord ~limit:200000 ~rate:24. ~due_day:(day 20) ())) (def_script x))
    [ ("deferred, $100 a month", 10000, Deferred_at_zero, plan 6 1., true, true); ("deferred, $200 a month, included in grace, floor on the whole", 20000, Deferred_at_zero, plan 6 1., false, false);
      ("deferred, $100 a month, minimum part at its rate, plan at 18% without the penalty", 10000, Deferred_at_its_rate, plan ~rate:18. ~pen:false 6 1., true, true) ];
  run ~balance:0 "deferred, late then paid" (ok (Terms.make ~deferred:(plan 18 3.5) ~limit:200000 ~rate:24. ~due_day:(day 20) ()))
    ([ [ Borrow_deferred 80000; Borrow 10000 ] ] @ empty 150 @ monthly 20000 12 @ empty 30);
 (* promotional purchases: P1 $500 at 0 % for 6 months (then 24 %), a deferred D1 $300, A $200; paying $80 a month;
     late for three months in the second run *)
  let pp = { p_months = 6; p_rate = 0.; p_after_rate = 24.; p_min_percent = 2.; p_penalty = true } in
  run ~balance:0 "promotional and deferred purchases, $80 a month" (ok (Terms.make ~promo:pp ~deferred:(plan 9 1.) ~limit:200000 ~rate:24. ~due_day:(day 20) ()))
    ([ [ Borrow_promo 50000; Borrow_deferred 30000; Borrow 20000 ] ] @ monthly 8000 11);
  run ~balance:0 "promotional purchase, late then paid" (ok (Terms.make ~promo:{ pp with p_months = 12; p_rate = 5. } ~limit:200000 ~rate:24. ~due_day:(day 20) ()))
    ([ [ Borrow_promo 50000; Borrow 5000 ] ] @ empty 150 @ monthly 15000 10);
  (* several plans: deferred 6 and 12 months, promotional 0 % for 6 and 9.99 % for 18 *)
  run ~balance:0 "several plans of each kind" (ok (Terms.make ~deferred:(plan 6 1.) ~more_deferred:[ plan 12 3.5 ]
      ~promo:{ p_months = 6; p_rate = 0.; p_after_rate = 24.; p_min_percent = 1.; p_penalty = true }
      ~more_promo:[ { p_months = 18; p_rate = 9.99; p_after_rate = 24.; p_min_percent = 2.; p_penalty = false } ] ~limit:500000 ~rate:24. ~due_day:(day 20) ()))
    ([ [ Under_plan (Deferred_purchase, 1, 60000); Under_plan (Deferred_purchase, 0, 30000); Under_plan (Promo_purchase, 1, 50000); Borrow 20000 ] ] @ empty 30
     @ [ [ Under_plan (Promo_purchase, 0, 40000); Under_plan (Promo_purchase, 3, 100) ] ] @ monthly 15000 14);
 (* a transfer offer: 0 % for 6 months then 24 %, $5 or 5 % into the transfer's own balance; then into A *)
  let tf = { t_months = Some 6; t_rate = 0.; t_after_rate = 24.; t_min_percent = 1.; t_penalty = true; t_fee = { flat = 500; percent_of = 5.; into_first = false } } in
  List.iter (fun (label, x) ->
    run ~balance:0 label (ok (Terms.make ~transfer_offer:x ~limit:300000 ~rate:24. ~due_day:(day 20) ()))
      ([ [ Borrow 20000 ] ] @ empty 40 @ [ [ Transfer_offer 100000 ] ] @ monthly 9000 9 @ [ [ Transfer_offer 50000 ] ] @ monthly 9000 2))
    [ ("transfer offer, fee into the transfer", tf); ("transfer offer, fee into A", { tf with t_fee = { tf.t_fee with into_first = true } });
      ("transfer with no offer, at 26.99 %", { tf with t_months = None; t_rate = 0.; t_after_rate = 26.99 }) ];
  run ~balance:0 "no deferred plan" (ok (Terms.make ~limit:200000 ~rate:24. ~due_day:(day 20) ())) [ [ Borrow_deferred 1000 ] ]

(* Deadlines: every 1st-28th day of every month 2026-2030, printed where it moves (weekends and holidays). *)
let () =
  for y = 2026 to 2030 do for m = 1 to 12 do for d = 1 to 28 do
    let due = date y m d in let dl = deadline_for due in
    if Date.compare dl due <> 0 then Printf.printf "deadline %s -> %s\n" (Date.to_string due) (Date.to_string dl)
  done done done
