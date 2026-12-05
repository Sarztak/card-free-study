(* ============================================================================================================
   CARD (layer 1): what exists, and the makers that check it.
   Every type that carries values is private: it can be read anywhere but built only through its maker, which refuses
   invalid values with a list of problems. The invariants (invariants.ml) are a second check over a whole run, for
   what one value alone can't show.
   Level 0: a limit, one yearly rate, interest every day, borrow up to what's available, pay any amount (extra is a credit).
   Level 1, step 1: the card has dates. A statement closes once a month, the interest built up since the last one is
   charged on it as one row, and each statement has a due date. Nothing happens yet if the due date passes: the minimum,
   late fee, penalty rate and charge-off are the next steps (README.md).
   Files: calendar.ml -> card.ml (what exists) -> rules.ml (how things happen) -> invariants.ml (what must always hold).
   Default values live in the makers (optional arguments) and are explained in DEFAULTS.md.
   ============================================================================================================ *)

open Calendar

type money = int          (* cents. Amounts that move are > 0; the row says which way *)
type percent = float      (* 24.99 means 24.99 % a year *)

(* Days in the year used to turn the yearly rate into a daily one (CFPB: APR divided by "either 360 or 365"). *)
type day_basis = Days_360 | Days_365
let days_in_year = function Days_360 -> 360 | Days_365 -> 365

(* Whether interest earns interest (CFPB, "Credit card contract definitions"). *)
type compounding = Compounded_daily | Not_compounded

(* When the statement closes. Issuers differ (DEFAULTS.md):
   Days_before_due n   n days before each due date; the due date is fixed, the statement date moves with month lengths.
   Fixed_day d         the same day every month; the gap to the due date then changes, so the maker checks every month.
   A fixed day moved off weekends and holidays needs a holiday calendar: timing layer. *)
type statement_rule = Days_before_due of int | Fixed_day of day_of_month

(* Days from the statement closing in month m (year y) to the next due day: fixed-day cards only. *)
let fixed_gap y m ~statement_day ~due_day =
  let s = day_in y m statement_day and d_same = day_in y m due_day in
  if d_same > s then d_same - s
  else let y', m' = if m = Dec then (y + 1, Jan) else (y, month_of_number (month_number m + 1)) in
    days_in y m - s + day_in y' m' due_day

(* ---------- terms ---------- *)
type terms_problem =
  | Limit_not_above_zero                (* a card with nothing to borrow isn't a credit card *)
  | Rate_below_zero                     (* no upper limit: there is no general federal cap (CRS IF12861, Mar 2026) *)
  | Gap_under_21_days of int            (* 12 CFR 1026.5(b)(2)(ii): the statement at least 21 days before the due date *)
  | Due_under_21_days_after_statement of { in_month : month; days : int }
  | Minimum_interest_below_zero
  | Credit_cap_below_zero

(* The card's terms: fixed when the card is opened.
   due_day           the same date every month (12 CFR 1026.7(b)(11); comment 7(b)(11)-6: a numbered day or the last day).
   minimum_interest  if any interest is charged on a statement, at least this much (an issuer term; Citi: $2). Default 0.
   credit_cap        the largest credit the card will hold: None = no cap (the law sets none, 12 CFR 1026.11);
                     Some 0 = no credit at all; Citi caps it at the credit limit. Default None. *)
module Terms : sig
  type t = private { limit : money; rate : percent; day_basis : day_basis; compounding : compounding;
                     due_day : day_of_month; statement_rule : statement_rule; minimum_interest : money; credit_cap : money option }
  val make : ?day_basis:day_basis -> ?compounding:compounding -> ?statement_rule:statement_rule -> ?minimum_interest:money ->
    ?credit_cap:money option -> limit:money -> rate:percent -> due_day:day_of_month -> unit -> (t, terms_problem list) result
end = struct
  type t = { limit : money; rate : percent; day_basis : day_basis; compounding : compounding;
             due_day : day_of_month; statement_rule : statement_rule; minimum_interest : money; credit_cap : money option }
  let make ?(day_basis = Days_360) ?(compounding = Compounded_daily) ?(statement_rule = Days_before_due 25)
      ?(minimum_interest = 0) ?(credit_cap = None) ~limit ~rate ~due_day () =
    let dates = match statement_rule with
      | Days_before_due n -> if n < 21 then [ Gap_under_21_days n ] else []
      | Fixed_day statement_day ->            (* every month of a leap year and a common year *)
        List.sort_uniq compare (List.concat_map (fun y -> List.filter_map (fun m ->
          let g = fixed_gap y m ~statement_day ~due_day in
          if g < 21 then Some (Due_under_21_days_after_statement { in_month = m; days = g }) else None) all_months) [ 2024; 2025 ]) in
    let ps = (if limit <= 0 then [ Limit_not_above_zero ] else []) @ (if rate < 0. then [ Rate_below_zero ] else []) @ dates
             @ (if minimum_interest < 0 then [ Minimum_interest_below_zero ] else [])
             @ (match credit_cap with Some c when c < 0 -> [ Credit_cap_below_zero ] | _ -> []) in
    if ps = [] then Ok { limit; rate; day_basis; compounding; due_day; statement_rule; minimum_interest; credit_cap } else Error ps
end
type terms = Terms.t

(* ---------- statement ---------- *)
type statement_problem =
  | Period_ends_before_it_starts
  | Amount_below_zero                   (* purchases, payments and interest are totals of positive amounts *)
  | Closing_does_not_add_up             (* closing = opening + purchases - payments + interest *)
  | Due_under_21_days_after_close       (* 12 CFR 1026.5(b)(2)(ii) *)

(* A statement: what happened in one statement period, as the card shows it. No minimum yet. *)
module Statement : sig
  type t = private { from_ : date; closed_on : date; opening : money; purchases : money; payments : money;
                     interest : money; closing : money; due : date }
  val make : from_:date -> closed_on:date -> opening:money -> purchases:money -> payments:money -> interest:money ->
    closing:money -> due:date -> (t, statement_problem list) result
end = struct
  type t = { from_ : date; closed_on : date; opening : money; purchases : money; payments : money;
             interest : money; closing : money; due : date }
  let make ~from_ ~closed_on ~opening ~purchases ~payments ~interest ~closing ~due =
    let ps = (if Date.compare closed_on from_ < 0 then [ Period_ends_before_it_starts ] else [])
             @ (if purchases < 0 || payments < 0 || interest < 0 then [ Amount_below_zero ] else [])
             @ (if closing <> opening + purchases - payments + interest then [ Closing_does_not_add_up ] else [])
             @ (if Date.compare due closed_on <= 0 || days_between closed_on due < 21 then [ Due_under_21_days_after_close ] else []) in
    if ps = [] then Ok { from_; closed_on; opening; purchases; payments; interest; closing; due } else Error ps
end
type statement = Statement.t

(* ---------- state ---------- *)
type state_problem =
  | Unpaid_interest_outside_balance     (* 0 <= unpaid_interest <= the balance owed (0 when in credit) *)
  | Built_up_interest_below_zero
  | Period_totals_below_zero
  | Next_statement_not_ahead            (* period_from <= next_close and today <= next_close *)
  | Credit_over_cap

(* What is true at the start of a day.
   today            the date
   balance          what is owed, charged interest included. Above the limit is possible (interest can put it there).
                    Below zero is a credit (12 CFR 1026.11); a credit earns no interest.
   unpaid_interest  the part of the balance that is charged interest not yet paid off (only matters without compounding).
   accrued          interest built up since the last statement, not yet charged, in cents, unrounded.
   period_*         what happened since the last statement, for the next statement.
   next_close       the day the current statement period ends.
   statements       all statements so far, newest first.
   interest_so_far  all interest charged since the start. *)
module State : sig
  type t = private { today : date; balance : money; unpaid_interest : money; accrued : float;
                     period_from : date; period_opening : money; period_purchases : money; period_payments : money;
                     next_close : date; statements : statement list; interest_so_far : money }
  val make : terms -> today:date -> balance:money -> unpaid_interest:money -> accrued:float -> period_from:date ->
    period_opening:money -> period_purchases:money -> period_payments:money -> next_close:date -> statements:statement list ->
    interest_so_far:money -> (t, state_problem list) result
  (* The same state with some values changed, checked again. *)
  val update : terms -> t -> ?today:date -> ?balance:money -> ?unpaid_interest:money -> ?accrued:float -> ?period_from:date ->
    ?period_opening:money -> ?period_purchases:money -> ?period_payments:money -> ?next_close:date -> ?statements:statement list ->
    ?interest_so_far:money -> unit -> (t, state_problem list) result
end = struct
  type t = { today : date; balance : money; unpaid_interest : money; accrued : float;
             period_from : date; period_opening : money; period_purchases : money; period_payments : money;
             next_close : date; statements : statement list; interest_so_far : money }
  let check (t : terms) f =
    let ps = (if f.unpaid_interest < 0 || f.unpaid_interest > max 0 f.balance then [ Unpaid_interest_outside_balance ] else [])
             @ (if f.accrued < 0. then [ Built_up_interest_below_zero ] else [])
             @ (if f.period_purchases < 0 || f.period_payments < 0 || f.interest_so_far < 0 then [ Period_totals_below_zero ] else [])
             @ (if Date.compare f.period_from f.next_close > 0 || Date.compare f.today f.next_close > 0 then [ Next_statement_not_ahead ] else [])
             @ (match t.Terms.credit_cap with Some c when f.balance < -c -> [ Credit_over_cap ] | _ -> []) in
    if ps = [] then Ok f else Error ps
  let make t ~today ~balance ~unpaid_interest ~accrued ~period_from ~period_opening ~period_purchases ~period_payments
      ~next_close ~statements ~interest_so_far =
    check t { today; balance; unpaid_interest; accrued; period_from; period_opening; period_purchases; period_payments;
              next_close; statements; interest_so_far }
  let update t s ?(today = s.today) ?(balance = s.balance) ?(unpaid_interest = s.unpaid_interest) ?(accrued = s.accrued)
      ?(period_from = s.period_from) ?(period_opening = s.period_opening) ?(period_purchases = s.period_purchases)
      ?(period_payments = s.period_payments) ?(next_close = s.next_close) ?(statements = s.statements)
      ?(interest_so_far = s.interest_so_far) () =
    check t { today; balance; unpaid_interest; accrued; period_from; period_opening; period_purchases; period_payments;
              next_close; statements; interest_so_far }
end
type state = State.t

(* ---------- actions and rows ---------- *)
type action = Borrow of money | Pay of money

type what = Borrowed | Paid | Interest
type row_problem = Row_amount_not_above_zero
module Row : sig
  type t = private { on_ : date; what : what; amount : money; balance_after : money }
  val make : on_:date -> what:what -> amount:money -> balance_after:money -> (t, row_problem list) result
end = struct
  type t = { on_ : date; what : what; amount : money; balance_after : money }
  let make ~on_ ~what ~amount ~balance_after = if amount <= 0 then Error [ Row_amount_not_above_zero ] else Ok { on_; what; amount; balance_after }
end
type row = Row.t

(* The rules only ever build values that should be valid; a refusal there is a bug in the engine, so it stops the run. *)
exception Engine_bug of string
let must what = function Ok x -> x | Error _ -> raise (Engine_bug what)
