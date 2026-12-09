(* Random play: many cards, random terms, five years each: a random story. The person borrows at random (into every kind
   of balance) and pays the way a payer profile says, switching profile now and then: random lateness per minimum, pays in
   full, pays the grace amount only, minimum only, revolver, late streaks, gone. After every day the rules and the expected
   consequences of every trigger are checked; at the end of each run the whole-run invariants are checked too. Prints
   only failures, then a count.
   Run: card/model/tests/run_tests.sh. Replay one story in plain lines: STORY=<seed> ./test_random *)
open Calendar
open Card
open Card.State
open Card.Due
open Rules

let runs = try int_of_string Sys.argv.(1) with _ -> 300
let failures = ref 0 and checks = ref 0 and seen = Hashtbl.create 16
let fail seed today msg =
  incr failures;
  if !failures <= 20 then Printf.printf "FAIL seed %d, %s: %s (replay: STORY=%d)\n" seed (Date.to_string today) msg seed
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
  let transfer_offer = if Random.bool () then None else Some { t_months = (if Random.int 4 = 0 then None else Some (6 + Random.int 19)); t_rate = pick [ 0.; 3.99 ]; t_after_rate = pick [ rate; 26.99 ]; t_min_percent = pick [ 1.; 2. ]; t_penalty = Random.bool (); t_fee = { flat = 500; percent_of = pick [ 3.; 5. ]; into_first = Random.bool () } } in
  let plans_left_out_of_grace = Random.bool () and floor_ordinary_only = Random.bool () in
  let more_deferred = if deferred = None || Random.bool () then [] else [ { d_months = 6 + Random.int 19; d_min_percent = 3.5; d_rate = pick [ rate; 26.99 ]; d_penalty = Random.bool () } ] in
  let more_promo = if promo = None || Random.bool () then [] else [ { p_months = 6 + Random.int 19; p_rate = pick [ 0.; 9.99 ]; p_after_rate = pick [ rate; 26.99 ]; p_min_percent = 2.; p_penalty = Random.bool () } ] in
  match Terms.make ?deferred ~more_deferred ~deferred_rank ?promo ~more_promo ?transfer_offer ~plans_left_out_of_grace ~floor_ordinary_only ~equal_rates ~minimum_to ~judged_on ~more_balances ~grace ~statement_rule ?penalty_rate ~review_return ~annual_fee:(pick [ 0; 9500 ]) ~limit:(pick [ 50000; 100000; 500000 ]) ~rate ~due_day () with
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
  (* (after a charge-off the card is frozen: nothing ends or changes any more) *)
  if mid.charged_off = None then List.iteri (fun i (p' : part) -> match p'.lot, (List.nth mid.parts i).lot with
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

(* The expected consequences of the day's triggers, worked out from the terms, not from the engine's own functions. *)
let check_triggers seed (t : terms) (mid : state) (s' : state) (rows : Card.row list) =
  let err = fail seed s'.today in
  let n = List.length t.Terms.balances in
  (* card fees land in the lowest-rate of the card's own balances, never in a plan balance *)
  List.iter (fun (r : Card.row) -> match r.what, r.part with
    | (Late_fee | Annual_fee), Some i ->
      note "card fee placed";
      if i <> 0 then err (if i >= n then "a card fee went into a plan balance" else "a card fee did not go into A, the purchase balance")
    | Transaction_fee, Some i ->
      (* a transfer offer's fee: into the transfer itself, or A when the offer says so *)
      (match (List.nth s'.parts i).lot, t.Terms.transfer_offer with
       | Some l, _ when l.transfer -> note "transfer fee into the transfer"
       | None, x :: _ when i = 0 && x.t_fee.into_first && List.exists (fun (r : Card.row) -> r.what = Borrowed && (match r.part with Some k -> (match (List.nth s'.parts k).lot with Some l -> l.transfer | None -> false) | None -> false)) rows -> note "transfer fee into A"
       | _ -> ())
    | _ -> ()) rows;
  (* every balance's rate, from the terms: own or promotional rate, raised by the penalty where it applies *)
  let pen st = match st.stage, t.Terms.penalty_rate with Penalty _, Some p -> Some p | _ -> None in
  List.iteri (fun i (p : part) ->
    let base, applies = match p.lot with
      | None -> let b = List.nth t.Terms.balances i in
        ((match b.offer with Some o when Date.compare s'.today (add_months s'.opened_on o.months) < 0 -> o.offer_rate | _ -> b.rate), b.penalty)
      | Some l when l.deferred -> let d = List.nth t.Terms.deferred l.plan in (d.d_rate, d.d_penalty)
      | Some l when l.transfer -> let x = List.nth t.Terms.transfer_offer l.plan in ((if l.ended then x.t_after_rate else x.t_rate), x.t_penalty)
      | Some l -> let q = List.nth t.Terms.promo l.plan in ((if l.ended then q.p_after_rate else q.p_rate), q.p_penalty) in
    let own = match p.lot with None -> (List.nth t.Terms.balances i).rate | Some _ -> base in
    let expected = match pen s' with Some r when applies -> Float.max own r | _ -> base in
    if rate_of t s' i <> expected then err (Printf.sprintf "balance %d at %.2f%%, expected %.2f%%" i (rate_of t s' i) expected)) s'.parts;
  if pen s' <> None && List.exists (fun (p : part) -> p.lot <> None) s'.parts then note "plan balance under the penalty";
  if (match mid.stage, s'.stage with Penalty _, Normal -> true | _ -> false)
     && List.exists (fun (p : part) -> match p.lot with Some l -> not l.deferred && not l.ended | None -> false) s'.parts then note "promotional rate back after the penalty";
  (* a plan balance after its end date is charged interest every day it is owed (no grace) *)
  let statement_day = List.length s'.statements <> List.length mid.statements in
  if not statement_day && s'.charged_off = None then
    List.iteri (fun i (p' : part) -> if i < List.length mid.parts then
      let p = List.nth mid.parts i in
      match p.lot with
      | Some l when l.ended && p.amount - p.unpaid_interest - p.unpaid_fees > 0 && rate_of t mid i > 0. ->
        note "plan leftover charged daily";
        if p'.accrued <= p.accrued then err "a plan leftover had an interest-free day"
      | _ -> ()) s'.parts;
  (* the grace amount of a new statement: at most the statement, at least the statement less its plan balances *)
  (match s'.window with
   | Some w when statement_day ->
     let st = List.hd s'.statements in
     let plans = List.fold_left (fun a (p : part) -> match p.lot with Some l when not l.ended -> a + p.amount | _ -> a) 0 s'.parts in
     if w.statement > max 0 st.closing || w.statement < st.closing - plans then err "grace amount outside the statement less its plan balances"
   | _ -> ())

(* Payer profiles: how the person pays this month. *)
type profile = Random_lateness | Pays_in_full | Pays_grace_amount | Minimum_only | Revolver | Late_streak of int | Gone
let profile_name = function Random_lateness -> "random lateness" | Pays_in_full -> "pays in full" | Pays_grace_amount -> "pays the grace amount"
  | Minimum_only -> "minimum only" | Revolver -> "revolver" | Late_streak k -> Printf.sprintf "late streak (%d to skip)" k | Gone -> "gone"
let random_profile () = match Random.int 14 with
  | 0 | 1 | 2 | 3 -> Random_lateness | 4 | 5 -> Pays_in_full | 6 | 7 -> Pays_grace_amount | 8 | 9 -> Minimum_only
  | 10 | 11 -> Revolver | 12 -> Late_streak (1 + Random.int 4) | _ -> Gone

let story = try Some (int_of_string (Sys.getenv "STORY")) with _ -> None
let money c = Printf.sprintf "%s$%d.%02d" (if c < 0 then "-" else "") (abs c / 100) (abs c mod 100)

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
    let profile = ref (random_profile ()) in
    let telling = story = Some seed in
    let say fmt = Printf.ksprintf (fun m -> if telling then print_endline m) fmt in
    if telling then say "Story %d: limit %s, A %.2f%%%s%s%s; payer: %s" seed (money t.Terms.limit) t.Terms.rate
        (if List.length t.Terms.balances > 1 then Printf.sprintf ", B %.2f%%" (List.nth t.Terms.balances 1).rate else "")
        (String.concat "" (List.map (fun (d : deferred_plan) -> Printf.sprintf ", deferred plan %d months at %.2f%%" d.d_months d.d_rate) t.Terms.deferred))
        (String.concat "" (List.map (fun (q : promo_plan) -> Printf.sprintf ", promotional plan %.2f%% for %d months then %.2f%%" q.p_rate q.p_months q.p_after_rate) t.Terms.promo))
        (profile_name !profile);
    (* what the profile pays today *)
    let profile_pays (s : state) = match !profile with
      | Random_lateness -> List.filter_map (fun d -> match plan_for s d with
            | Some k when Date.compare (add_days d.deadline k) s.today = 0 && d.left > 0 -> Some (Pay (d.left, if Random.int 10 = 0 then after_cutoff else noon))
            | _ -> None) s.dues
      | Gone -> []
      | Late_streak _ -> []
      | Pays_in_full -> (match s.window with Some w when Date.compare w.deadline s.today = 0 && s.balance > 0 -> [ Pay (s.balance, noon) ]
                         | _ -> List.filter_map (fun d -> if Date.compare d.deadline s.today = 0 && d.left > 0 then Some (Pay (max d.left (max 1 s.balance), noon)) else None) s.dues)
      | Pays_grace_amount -> (match s.window with Some w when Date.compare w.deadline s.today = 0 && w.statement > w.paid -> [ Pay (w.statement - w.paid, noon) ]
                              | _ -> List.filter_map (fun d -> if Date.compare d.deadline s.today = 0 && d.left > 0 then Some (Pay (d.left, noon)) else None) s.dues)
      | Minimum_only -> List.filter_map (fun d -> if Date.compare d.deadline s.today = 0 && d.left > 0 then Some (Pay (d.left, noon)) else None) s.dues
      | Revolver -> let due_today = List.fold_left (fun a d -> if Date.compare d.deadline s.today = 0 then a + d.left else a) 0 s.dues in
        if due_today > 0 then [ Pay (due_today + Random.int (max 1 (s.balance - due_today + 1)), noon) ] else [] in
    let rec go n s rows = if n = 0 then (s, rows) else
      let acts =
        (if Random.int 100 < borrow_chance then (let i = Random.int (List.length t.Terms.balances) in [ Borrow_in (i, 1 + Random.int (max 1 (available_in t s i / 3 + 1))) ]) else [])
        @ (if t.Terms.deferred <> [] && Random.int 100 < borrow_chance / 3 then [ Under_plan (Deferred_purchase, Random.int (List.length t.Terms.deferred), 1 + Random.int (max 1 (available t s / 3 + 1))) ] else [])
        @ (if t.Terms.promo <> [] && Random.int 100 < borrow_chance / 3 then [ Under_plan (Promo_purchase, Random.int (List.length t.Terms.promo), 1 + Random.int (max 1 (available t s / 3 + 1))) ] else [])
        @ (if t.Terms.transfer_offer <> [] && Random.int 300 < borrow_chance / 3 then [ Under_plan (Plan_transfer, Random.int (List.length t.Terms.transfer_offer), 1 + Random.int (max 1 (available t s / 2 + 1))) ] else [])
        @ profile_pays s
        @ (if Random.int 400 = 0 && s.balance > 0 then [ Pay (s.balance, noon) ] else []) in
      let mid = List.fold_left (fun s a -> match act t s a with Ok (s', _) -> s' | Error _ -> s) s acts in
      let s', day_rows, _, st = run_day t s acts in
      check_stage seed t mid s';
      check_triggers seed t mid s' day_rows;
      if telling then begin
        let nm i = (rule t s' i).name in
        List.iter (fun (r : Card.row) -> say "%s  %s %s%s  (balance %s)" (Date.to_string r.on_)
          (match r.what with Borrowed -> "bought" | Paid -> "paid" | Interest -> "interest" | Late_fee -> "late fee" | Annual_fee -> "annual fee" | Transaction_fee -> "fee")
          (money r.amount) (match r.part with Some i -> " in " ^ nm i | None -> "") (money r.balance_after)) day_rows;
        Option.iter (fun (x : statement) -> say "%s  STATEMENT closing %s, minimum %s due %s%s" (Date.to_string x.closed_on) (money x.closing) (money x.minimum) (Date.to_string x.due)
          (match s'.window with Some w -> ", grace amount " ^ money w.statement | None -> "")) st;
        (match mid.charged_off, s'.charged_off with None, Some d -> say "%s  CHARGED OFF: %s still owed" (Date.to_string d) (money s'.balance) | _ -> ());
        let kind = function Normal -> 0 | Notice_given _ -> 1 | Penalty _ -> 2 in
        if kind s'.stage <> kind mid.stage then say "%s  RATE STAGE %s" (Date.to_string s'.today) (match s'.stage with
          | Normal -> "normal" | Notice_given d -> "notice: penalty from " ^ Date.to_string d | Penalty _ -> "penalty rate starts");
        List.iteri (fun i (p' : part) -> match p'.lot, (if i < List.length mid.parts then (List.nth mid.parts i).lot else None) with
          | Some l', Some l when l'.ended && not l.ended -> say "%s  %s's plan ended with %s left" (Date.to_string mid.today) (nm i) (money (List.nth mid.parts i).amount)
          | _ -> ()) s'.parts
      end;
      (* at each statement, the profile may change; a late streak counts down *)
      if st <> None then begin
        (match !profile with Late_streak k -> profile := (if k <= 1 then Minimum_only else Late_streak (k - 1)) | _ -> ());
        if Random.int 100 < 15 then (profile := random_profile (); say "%s  payer now: %s" (Date.to_string s'.today) (profile_name !profile));
        note ("payer: " ^ profile_name (match !profile with Late_streak _ -> Late_streak 0 | p -> p))
      end;
      go (n - 1) s' (List.rev_append day_rows rows) in
    let final, rows = go (5 * 365) start [] in
    let broken = Invariants.check t ~start ~rows:(List.rev rows) ~final in
    List.iter (fun i -> note ("BROKEN " ^ Invariants.says i); fail seed final.today ("whole-run invariant broken: " ^ Invariants.says i)) broken

let () =
  (match story with Some k -> run k; exit 0 | None -> ());
  for seed = 1 to runs do run seed done;
  Printf.printf "random play: %d runs, %d days checked, %d failures (%s)\n" runs !checks !failures
    (String.concat ", " (List.map (fun (k, v) -> Printf.sprintf "%s %d" k v) (List.sort compare (Hashtbl.fold (fun k v a -> (k, v) :: a) seen []))));
  if !failures > 0 then exit 1
