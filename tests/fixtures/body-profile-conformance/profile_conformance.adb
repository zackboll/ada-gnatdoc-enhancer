with Profile_Shadow;
package body Profile_Conformance is
   use Profile_Shadow;
   use all type Profile_Shadow.Foreign_Mode;

   function Expression_Body (Count : Integer) return Integer is (Count);
   function Ordinary (Count : Integer := 1) return Integer is
   begin
      return Count;
   end Ordinary;
   procedure Selected (Enabled : Boolean := Standard.False) is
   begin
      null;
   end Selected;
   procedure Deferred (Count : Integer := Deferred_Count) is
   begin
      null;
   end Deferred;
   procedure Scientific (Gain : Float := 1.0E0) is
   begin
      null;
   end Scientific;
   procedure Respelling (Gain : Float := 1.0) is
   begin
      null;
   end Respelling;
   procedure Object_Access (Value : access Item) is
   begin
      null;
   end Object_Access;
   procedure Visit (Action : access protected function (Value : Other_Item; Count : Integer) return Mode) is
   begin
      null;
   end Visit;
   procedure Visit (Action : not null access procedure (Value : in out Item; Count : Integer)) is
   begin
      null;
   end Visit;
   procedure Class_Wide (Value : Profile_Conformance.Item'Class) is
   begin
      null;
   end Class_Wide;
   procedure Named (Count : Integer := Default_Count; Enabled : Boolean := False; Setting : Mode := Automatic) is
   begin
      if Count /= 7 or else Enabled or else Setting /= Automatic then
         raise Program_Error;
      end if;
   end Named;
   procedure Literals (Label : String := "a""b"; Gain : Float := 1.0) is
   begin
      null;
   end Literals;
end Profile_Conformance;