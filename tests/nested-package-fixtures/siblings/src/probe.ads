package Probe is
   type Status is (Success, Failure);

   generic
      type Element is private;
   package Left is
      subtype Result is Element;
      procedure Failed (Why : Status) is null;
      procedure Choose (Value : Element) is null;
      procedure Choose (Value : Status) is null;
   private
      subtype Secret is Element;
   end Left;

   generic
      type Element is private;
      type Items is array (Positive range <>) of Element;
   package Right is
      subtype Result is Element;
      subtype Values is Items;
      procedure Failed (Why : Status) is null;
   end Right;

   subtype After is Status;
end Probe;