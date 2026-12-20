package Probe is
   generic
      Seed : Integer;
   package Nested is
      subtype Item is Integer range 0 .. Seed;
   end Nested;
end Probe;