package Lib.Shared is
   type Outcome is (Ok, Failed);
   type Report is record
      Value : Integer := 0;
   end record;
   type Base is tagged null record;
end Lib.Shared;
