package body Library.Leases is
   package C renames Library.Secret;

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

   procedure Retained (Value : Integer) is
   begin
      null;
   end Retained;
end Library.Leases;