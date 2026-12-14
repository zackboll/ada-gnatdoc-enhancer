with Kinds;
package body Leases is
   package C renames Kinds;

   procedure Close (Handle : aliased in out C.Handle) is
   begin
      Handle := 0;
   end Close;

   procedure Close (Request : in out Navigation_Request) is
   begin
      Request := 0;
   end Close;

   procedure Close (Frame : in out Frame_Lease) is
   begin
      Frame := 0;
   end Close;

   procedure Modes (A : aliased in Frame_Lease;
                    B : aliased in Frame_Lease;
                    C : aliased Frame_Lease;
                    D : aliased out Frame_Lease;
                    E : aliased in out Frame_Lease) is
   begin
      D := A + B + C;
      E := E + D;
   end Modes;

   procedure Text (Value : String := "Case ""Ada"" -- inside") is
   begin
      null;
   end Text;

   function Retained (Value : Integer) return Integer is (Value);

   procedure Ordinary (Value : Integer) is
   begin
      null;
   end Ordinary;

   procedure Unsupported (Value : Integer) is
   begin
      null;
   end Unsupported;

   procedure Unsupported (Value : access Integer) is
   begin
      null;
   end Unsupported;
end Leases;