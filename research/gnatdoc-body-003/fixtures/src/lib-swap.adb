package body Lib.Swap is
   package Shared renames Lib.Other;
   package Other renames Lib.Shared;

   function Pick (Value : Integer) return Shared.Outcome is
     (if Value = 0 then Shared.Yes else Shared.No);

   function Pick (Value : Integer) return Other.Outcome is
     (if Value = 0 then Other.Ok else Other.Failed);
end Lib.Swap;
