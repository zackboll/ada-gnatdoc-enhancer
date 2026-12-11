package body Lib.Hide is
   use Lib.Shared;
   subtype Outcome is Lib.Shared.Outcome;

   function Same (Value : Integer) return Outcome is (if Value = 0 then Ok else Failed);
end Lib.Hide;
