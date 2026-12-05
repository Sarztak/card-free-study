(* ============================================================================================================
   CARD (layer 1): what exists, and the makers that check it.
   Level 0: the barest card that lends money. A limit, one yearly rate, a balance that grows by interest every
   day, borrowing up to the limit, paying any amount up to what is owed. No statement, no due date, no minimum,
   no grace period, no fees: those are later levels (README.md).
   Files: card.ml (what exists) -> rules.ml (how things happen) -> invariants.ml (what must always hold).
   Default values live in the makers (optional arguments) and are explained in DEFAULTS.md.
   ============================================================================================================ *)

type money = int          (* cents. Amounts that move are > 0; the row says which way *)
type percent = float      (* 24.99 means 24.99 % a year *)

(* Days in the year used to turn the yearly rate into a daily one. Set by the issuer in the card agreement
   (CFPB, "What is a daily periodic rate?": APR divided by "either 360 or 365, depending on the card issuer"). *)
type day_basis = Days_360 | Days_365
let days_in_year = function Days_360 -> 360 | Days_365 -> 365

(* Whether interest earns interest. Set by the issuer (CFPB, "Credit card contract definitions": the daily balance
   method with compounding adds the prior day's interest to the daily balance; without compounding the daily
   balance excludes unpaid finance charges). *)
type compounding = Compounded_daily | Not_compounded

type problem =
  | Limit_not_above_zero                (* a card with nothing to borrow isn't a credit card *)
  | Rate_below_zero                     (* no upper limit: there is no general federal cap (CRS IF12861, Mar 2026) *)

(* The card's terms: fixed when the card is opened. *)
module Terms : sig
  type t = private { limit : money; rate : percent; day_basis : day_basis; compounding : compounding }
  val make : ?day_basis:day_basis -> ?compounding:compounding -> limit:money -> rate:percent -> unit -> (t, problem list) result
end = struct
  type t = { limit : money; rate : percent; day_basis : day_basis; compounding : compounding }
  let make ?(day_basis = Days_360) ?(compounding = Compounded_daily) ~limit ~rate () =
    let ps = (if limit <= 0 then [ Limit_not_above_zero ] else []) @ (if rate < 0. then [ Rate_below_zero ] else []) in
    if ps = [] then Ok { limit; rate; day_basis; compounding } else Error ps
end
type terms = Terms.t

(* What is true at the start of a day.
   balance          what is owed, interest already added included. Can be above the limit (interest can push it there).
                    Below zero is a credit: money the card holds for the person (12 CFR 1026.11: paying more than is owed
                    creates a credit balance, which the creditor must credit to the account). A credit earns no interest.
   unpaid_interest  the part of the balance that is interest not yet paid off. Only matters without compounding,
                    where it earns no interest. 0 <= unpaid_interest <= the balance owed (0 when in credit).
   carry            interest worked out but smaller than a cent, kept for the next day so nothing is lost. 0 <= carry < 1 (cents).
   interest_so_far  all interest added since the start, for showing. *)
type state = { day : int; balance : money; unpaid_interest : money; carry : float; interest_so_far : money }

(* The starting point: day 0 and what is already owed (all of it treated as borrowed money, none as unpaid interest).
   A negative starting balance is a credit already on the card. *)
let start ~balance = { day = 0; balance; unpaid_interest = 0; carry = 0.; interest_so_far = 0 }

(* What a person can do. *)
type action = Borrow of money | Pay of money

(* What gets recorded: one row per movement, like a bank shows. *)
type what = Borrowed | Paid | Interest
type row = { on_day : int; what : what; amount : money; balance_after : money }
