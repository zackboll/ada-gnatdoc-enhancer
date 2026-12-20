package Probe is
   generic
      type Element is private;
   package Nested is
      subtype Item is Element;
   end Nested;
end Probe;