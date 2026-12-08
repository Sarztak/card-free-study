(* Random play: many cards, random terms, five years each, with a person who borrows at random and pays each minimum on
   time, a few days late, more than 60 days late, or never. After every day the rate stage is checked against the rules
   below; at the end of each run the whole-run invariants are checked too. Prints only failures, then a count.
   Run: card/model/tests/run_tests.sh *)
open Calendar
open Card
open Card.State
open Card.Due
open Rules

let runs = try int_of_string Sys.argv.(1) with _ -> 300
let failures = ref 0 and checks = ref 0 and seen = Hashtbl.create 16
let fail seed today msg =
  incr failures;
  if !failures <= 20 then Printf.printf "FAIL seed %d, %s: %s\n" seed (Date.to_string today) msg
let note k = Hashtbl.replace seen k (1 + Option.value ~default:0 (Hashtbl.find_opt seen k))

let pick l = List.nth l (Random.int (List.length l))
let day n = Option.get (Day_of_month.day n)
let after_cutoff = Result.get_ok (Clock.make ~hour:18 ~minute:0)

let random_terms () =
  let due_day = if Random.int 6 = 0 then Day_of_month.last_day else day (1 + Random.int 28) in
  let rate = pick [ 0.; 9.99; 19.99; 24.; 27.49; 29.99; 35. ] in
  let penalty_rate = if Random.int 5 = 0 then Some None else None in
  let review_return = if Random.bool () then Next_statement_period else Days_after_review (Random.int 46) in
  let statement_rule = if Random.int 3 = 0 then Fixed_day (day (1 + Random.int 28)) else Days_before_due (21 + Random.int 8) in
  let grace = pick [ No_grace_period; Grace_period 1; Grace_period 1; Grace_period 2 ] in
  let more_balances = if Random.bool () then [] else
      [ { min_percent = pick [ 1.; 2.; 3.5 ]; name = "B"; rate = pick [ 0.; 18.; 24.; 28.; 35. ]; grace = Random.bool (); cap = (if Random.bool () then None else Some (pick [ 10000; 30000 ])); fee = (if Random.bool () then None else Some { flat = 1000; percent_of = 5.; into_first = false }); penalty = Random.bool (); offer = (if Random.bool () then None else Some { offer_rate = 0.; months = 6 + Random.int 13 }) } ] in
  let minimum_to = pick [ Lowest_rate_first; In_proportion; Highest_rate_first ] and judged_on = pick [ Payment_day; Statement_first ] and equal_rates = pick [ Share_in_proportion; Soonest_end_first ] in
  let deferred = if Random.bool () then None else Some { d_months = 6 + Random.int 19; d_min_percent = pick [ 1.; 3.5 ]; d_rate = pick [ rate; 0.; 26.99 ]; d_penalty = Random.bool () } in
  let deferred_rank = pick [ Deferred_at_zero; Deferred_at_its_rate ] in
  let promo = if Random.bool () then None else Some { p_months = 6 + Random.int 19; p_rate = pick [ 0.; 5.99 ]; p_after_rate = pick [ rate; 29.99 ]; p_min_percent = pick [ 1.; 2.5 ]; p_penalty = Random.bool () } in
  let plans_left_out_of_grace = Random.bool () and floor_ordinary_only = Random.bool () in
  match Terms.make ?deferred ~deferred_rank ?promo ~plans_left_out_of_grace ~floor_ordinary_only ~equal_rates ~minimum_to ~judged_on ~more_balances ~grace ~statement_rule ?penalty_rate ~review_return ~annual_fee:(pick [ 0; 9500 ]) ~limit:(pick [ 50000; 100000; 500000 ]) ~rate ~due_day () with
  | Ok t -> Some t
  | Error _ -> None                                           (* a fixed statement day too close to the due day *)

(* How this person pays one minimum: days after its deadline, or never *)
let careful = ref false
let random_plan () = if !careful && Random.int 25 > 0 then Some 0 else match Random.int 20 with
  | n when n < 12 -> Some 0 | 12 | 13 -> Some (1 + Random.int 14) | 14 | 15 -> Some (20 + Random.int 40)
  | 16 | 17 -> Some (61 + Random.int 60) | 18 -> Some (150 + Random.int 60) | _ -> if Random.int 3 = 0 then None else Some (61 + Random.int 60)

(* The rate stage from one day to the next: [mid] is the state after the day's actions, [s'] after the end of the day. *)
let check_stage seed (t : terms) (mid : state) (s' : state) =
  incr checks;
  let today = s'.today in
  let over_60 = List.exists (fun d -> d.left > 0 && days_between d.due_on today > 60) mid.dues in
  let err = fail seed today in
  (match mid.stage, s'.stage with
   | Normal, Notice_given d ->
     note "notice";
     if t.Terms.penalty_rate = None then err "notice on a card with no penalty rate";
     if not over_60 then err "notice without a minimum more than 60 days late";
     if Date.compare d (add_days today 45) <> 0 then err "penalty not 45 days after notice"
   | Normal, Normal -> if over_60 && t.Terms.penalty_rate <> None then err "a minimum more than 60 days late but no notice"
   | Normal, Penalty _ -> err "penalty without notice"
   | Notice_given d, Penalty p ->
     note "penalty starts";
     if Date.compare d today <> 0 then err "penalty started on the wrong day";
     if not (p.on_time = 0 && p.streak_alive && p.clean && p.lower_on = None && Date.compare p.since d = 0
             && Date.compare p.next_review (add_months d 6) = 0) then err "penalty did not start fresh"
   | Notice_given d, Notice_given d' -> if Date.compare d d' <> 0 || Date.compare d today <= 0 then err "notice changed or overdue"
   | Notice_given _, Normal -> err "notice dropped without a penalty"
   | Penalty p, Penalty p' ->
     if Date.compare p.since p'.since <> 0 then err "penalty start moved";
     if p'.on_time < p.on_time then err "on-time count went down";
     if p'.on_time > p.on_time + 1 then err "on-time count jumped";
     if (not p.streak_alive) && p'.streak_alive then err "a closed six-in-a-row path reopened";
     if (not p'.streak_alive) && p.streak_alive then note "six in a row closed";
     (match p.lower_on, p'.lower_on with
      | Some x, Some y -> if Date.compare y x > 0 then err "return day moved later"
      | Some _, None -> err "a decided return was cancelled"
      | None, Some y ->
        let review = Date.compare p.next_review today = 0 in
        note (if review then "return decided by review" else "return decided by six on time");
        if review then (if days_between today y > 45 || Date.compare y today < 0 then err "review return not within 0-45 days")
        else if not (p'.on_time = 5 && p'.streak_alive) then err "return decided without six on time or a review"
      | None, None -> ());
     (match p.lower_on with Some x when Date.compare x today <= 0 -> err "past the return day but still penalty" | _ -> ())
   | Penalty p, Normal ->
     note "back to normal";
     (match p.lower_on with
      | Some x -> if Date.compare x today > 0 then err "back to normal before the return day"
      | None -> if not (Date.compare p.next_review today = 0 && t.Terms.review_return = Days_after_review 0) then err "back to normal with no decided return")
   | Penalty _, Notice_given _ -> err "notice while already at the penalty rate");
  (* charge-off: on the last day of a month when the oldest unpaid amount is 180+ days past its due date, and only then *)
  (match mid.charged_off, s'.charged_off with
   | None, off ->
     let ended = mid.today in
     let due = (Date.next ended).Date.month <> ended.Date.month
               && List.exists (fun d -> d.left > 0 && days_between d.due_on ended >= 180) mid.dues in
     (match off with
      | Some d -> note "charged off"; if not due || Date.compare d ended <> 0 then err "charged off when it shouldn't be"
      | None -> if due then err "180 days past due at the end of the month but not charged off")
   | Some d, Some d' -> if Date.compare d d' <> 0 || s'.balance <> mid.balance || Date.compare s'.today mid.today <> 0 then err "something happened after charge-off"
   | Some _, None -> err "charge-off undone");
  (* grace: a day in grace outside a statement's window builds up no interest; a window holds interest only on a grace card *)
  if mid.window = None && s'.window = None && mid.in_grace && t.Terms.grace <> No_grace_period && mid.charged_off = None then begin
    note "day in grace";
    List.iteri (fun i (p' : part) -> if (rule t mid i).grace && p'.accrued <> (List.nth mid.parts i).accrued
      then err "interest built up on a day in grace") s'.parts
  end;
  if t.Terms.grace = No_grace_period && (s'.window <> None) then err "a window on a card without a grace period";
  (match mid.window, s'.window with
   | Some w, None when mid.charged_off = None && s'.charged_off = None -> note (if w.paid >= w.statement then "statement paid in full" else "grace lost");
     if Date.compare w.deadline mid.today <> 0 then err "window settled on the wrong day"
   | _ -> ());
  (* deferred purchases: interest held while running (never charged then), dropped if paid to $0 by the end date, the
     plan ends on its end date, the penalty stops holding *)
  List.iteri (fun i (p' : part) -> match p'.lot, (List.nth mid.parts i).lot with
    | Some l', Some l ->
      if l'.built < 0. then err "held interest below zero";
      let penalty_starts = (match mid.stage, s'.stage with Notice_given _, Penalty _ -> true | _ -> false) in
      if running mid i && Date.compare l.ends_on mid.today <> 0 && not penalty_starts && p'.accrued > (List.nth mid.parts i).accrued +. 1e-9 then err "a running deferred balance built up charged interest";
      if not l.deferred && (l'.built <> 0. || l'.holding) then err "a promotional balance held interest";
      if not l.deferred && not l.ended && Date.compare l.ends_on mid.today = 0 then begin
        note "promotional plan ended"; if not l'.ended then err "promotional plan not ended on its end date" end
      else if not l.ended && Date.compare l.ends_on mid.today = 0 then begin
        if not l'.ended then err "deferred plan not ended on its end date";
        note (if (List.nth mid.parts i).amount = 0 then "deferred paid by its end date" else "deferred interest charged at the end");
        if (List.nth mid.parts i).amount = 0 && p'.accrued > (List.nth mid.parts i).accrued +. 1e-9 && l.holding then err "held interest charged though paid in full"
      end;
      (match mid.stage, s'.stage with Notice_given _, Penalty _ when l.deferred && not l.ended && l.holding -> note "deferred charged by the penalty";
         if l'.holding || l'.built <> 0. then err "penalty started but deferred interest still held" | _ -> ())
    | None, None -> () | _ -> err "a balance changed kind") (List.filteri (fun i _ -> i < List.length mid.parts) s'.parts);
  (* the rate charged follows the stage *)
  let r = rate_now t s' in
  (match s'.stage, t.Terms.penalty_rate with
   | Penalty _, Some p -> if r <> Float.max p t.Terms.rate then err "penalty stage but not the penalty rate"
   | _ -> if r <> t.Terms.rate then err "normal stage but not the card's rate")

let run seed =
  Random.init seed;
  match random_terms () with
  | None -> ()
  | Some t ->
    let start = Result.get_ok (open_card t ~on_:(date 2026 (1 + Random.int 12) (1 + Random.int 28)) ~balance:0) in
    let reformer = Random.bool () in                        (* half the people pay on time once the penalty rate starts *)
    careful := false;
    let plans = Hashtbl.create 64 in
    let plan_for (s : state) (d : due) = careful := reformer && (match s.stage with Penalty _ -> true | _ -> false); let k = Date.to_string d.due_on in
      match Hashtbl.find_opt plans k with Some p -> p | None -> let p = random_plan () in Hashtbl.add plans k p; p in
    let borrow_chance = pick [ 3; 10; 30 ] in
    let rec go n s rows = if n = 0 then (s, rows) else
      let acts =
        (if Random.int 100 < borrow_chance then (let i = Random.int (List.length t.Terms.balances) in [ Borrow_in (i, 1 + Random.int (max 1 (available_in t s i / 3 + 1))) ]) else [])
        @ (if t.Terms.deferred <> None && Random.int 100 < borrow_chance / 3 then [ Borrow_deferred (1 + Random.int (max 1 (available t s / 3 + 1))) ] else [])
        @ (if t.Terms.promo <> None && Random.int 100 < borrow_chance / 3 then [ Borrow_promo (1 + Random.int (max 1 (available t s / 3 + 1))) ] else [])
        @ List.filter_map (fun d -> match plan_for s d with
            | Some k when Date.compare (add_days d.deadline k) s.today = 0 && d.left > 0 ->
              Some (Pay (d.left, if Random.int 10 = 0 then after_cutoff else noon))
            | _ -> None) s.dues
        @ (if Random.int 400 = 0 && s.balance > 0 then [ Pay (s.balance, noon) ] else []) in
      let mid = List.fold_left (fun s a -> match act t s a with Ok (s', _) -> s' | Error _ -> s) s acts in
      let s', day_rows, _, _ = run_day t s acts in
      check_stage seed t mid s';
      go (n - 1) s' (List.rev_append day_rows rows) in
    let final, rows = go (5 * 365) start [] in
    let broken = Invariants.check t ~start ~rows:(List.rev rows) ~final in
    List.iter (fun i -> note ("BROKEN " ^ Invariants.says i); fail seed final.today ("whole-run invariant broken: " ^ Invariants.says i)) broken

let () =
  for seed = 1 to runs do run seed done;
  Printf.printf "random play: %d runs, %d days checked, %d failures (%s)\n" runs !checks !failures
    (String.concat ", " (List.map (fun (k, v) -> Printf.sprintf "%s %d" k v) (List.sort compare (Hashtbl.fold (fun k v a -> (k, v) :: a) seen []))));
  if !failures > 0 then exit 1
