package Leases is
   type Frame_Lease is new Integer;
   type Navigation_Request is new Integer;

   procedure Close (Frame : in out Frame_Lease);
   procedure Close (Request : in out Navigation_Request);
   procedure Modes (A, B : aliased Frame_Lease;
                    C : aliased in Frame_Lease;
                    D : aliased out Frame_Lease;
                    E : aliased in out Frame_Lease);
   procedure Text (Value : String := "Case ""Ada"" -- inside");

   function Retained (Value : Integer) return Integer;
   procedure Ordinary (Value : Integer);
   procedure Unsupported (Value : Integer);
end Leases;