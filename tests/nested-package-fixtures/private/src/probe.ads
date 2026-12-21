package Probe is
   subtype Visible is Integer;
private
   generic
      type Element is private;
   package Hidden is
      subtype Item is Element;
   end Hidden;
end Probe;