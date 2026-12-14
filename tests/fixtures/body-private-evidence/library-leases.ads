private with Library.Secret;

package Library.Leases is
   type Frame_Lease is new Integer;
   type Navigation_Request is new Integer;

   procedure Close (Frame : in out Frame_Lease);
   procedure Close (Request : in out Navigation_Request);
   procedure Retained (Value : Integer);
end Library.Leases;