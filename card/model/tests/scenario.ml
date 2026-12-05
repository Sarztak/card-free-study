(* One fixed scenario printed as rows. The game's engine prints the same scenario (card/game/scenario.js);
   run_tests.sh compares the two outputs line by line, so the game and the model can't drift apart. *)
open Card
open Rules

let money c = Printf.sprintf "%s%d.%02d" (if c < 0 then "-" else "") (abs c / 100) (abs c mod 100)
let name = function Borrowed -> "borrowed" | Paid -> "paid" | Interest -> "interest"

let run label t start script =
  Printf.printf "== %s\n" label;
  ignore (List.fold_left (fun s acts ->
    let s', rows, refused = run_day t s acts in
    List.iter (fun r -> Printf.printf "day %3d  %-9s %10s  balance %10s\n" r.on_day (name r.what) (money r.amount) (money r.balance_after)) rows;
    List.iter (fun (_, why) -> Printf.printf "day %3d  refused   %s\n" s.day (match why with
      | Amount_not_above_zero -> "amount not above zero" | Over_available m -> "over available " ^ money m)) refused;
    s') start script)

let ok = function Ok x -> x | Error _ -> failwith "bad scenario"
let script = [ [ Borrow 50000 ] ] @ List.init 9 (fun _ -> []) @ [ [ Pay 20000; Borrow 60000 ] ] @ List.init 19 (fun _ -> [])
             @ [ [ Borrow 5000; Pay 100000 ] ] @ List.init 5 (fun _ -> []) @ [ [ Pay 0; Borrow 120000; Borrow 9000 ] ] @ List.init 3 (fun _ -> [])

let () =
  run "default terms (360, compounded)" (ok (Terms.make ~limit:100000 ~rate:29.99 ())) (start ~balance:12345) script;
  run "365, not compounded" (ok (Terms.make ~day_basis:Days_365 ~compounding:Not_compounded ~limit:100000 ~rate:29.99 ())) (start ~balance:12345) script
