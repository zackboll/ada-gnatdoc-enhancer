package Probe is
   type Status is (Success, Failure);

   generic
      type Element is private;
   package Left is
      procedure Open (Value : Character := Character'('(')) is null;
      procedure Close (Value : Character := Character'(')')) is null;
      subtype Result is Element;
      procedure Failed (Why : Status) is null;
   end Left;

   generic
      type Element is private;
   package Right is
      procedure Quote (Value : Character := Character'(''')) is null;
      subtype Result is Element;
      procedure Failed (Why : Status) is null;
   end Right;

   generic
   package Empty is
   end Empty;

   procedure Last (Value : Character := Character'(';')) is null;
end Probe;
