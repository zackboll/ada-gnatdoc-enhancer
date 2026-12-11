with Lib.Other;
pragma Unreferenced (Lib.Other);
package body Lib.Pos is
   package R renames Lib.Shared;
   use Lib.Shared;
   type Raw_Handle is new Integer;

   --  Body-only overload of an unresolvable local type, a different formal
   --  name and explicit aliasing (E7/E10). It must never block or win.
   procedure Close (Raw : aliased in out Raw_Handle) is
   begin
      Raw := 0;
   end Close;

   function Status (Value : Integer) return Shared.Outcome is
     (if Value = 0 then Ok else Failed);

   function Last_Report return R.Report is
   begin
      return (Value => 1);
   end Last_Report;

   procedure Open (Path : String; Label : String := ""; Ratio : Float := 1.0) is
   begin
      null;
   end Open;

   procedure Configure (Enabled : Boolean := False; Limit : Integer := Default_Limit;
                        Speed : Mode := Fast) is
   begin
      null;
   end Configure;

   function Describe (Object : Shared.Base'Class) return Integer is (0);

   procedure Visit (Data : Buffer; Process : not null access procedure (Values : Buffer)) is
   begin
      Process (Data);
   end Visit;

   function Count (List : Item_Vectors.Vector) return Natural is (Natural (List.Length));

   function Check (Value : Integer) return Outcome is (if Value > 0 then Ok else Failed);

   procedure Close (Value : in out Item) is
   begin
      null;
   end Close;

   procedure Close (Handle : in out Buffer) is
   begin
      Handle := [others => 0];
   end Close;
end Lib.Pos;
