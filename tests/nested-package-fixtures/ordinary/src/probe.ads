package Probe is
   package Nested is
      generic
         type Element is private;
      package Hidden is
         subtype Item is Element;
      end Hidden;
   end Nested;
end Probe;