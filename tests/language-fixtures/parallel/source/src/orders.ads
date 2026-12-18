--  SPDX-License-Identifier: Apache-2.0
--  Enumerations that GNATdoc abbreviates.
package Orders is

   --  Twelve literals; GNATdoc abbreviates the list.
   type Order is
     (Alpha, Bravo, Charlie, Delta_Four, Echo, Foxtrot, Golf, Parallel,
      India, Juliett, Kilo, Lima);

   --  The same with comments, which leaves lone commas in GNATdoc's output.
   type Commented is
     (
      --  Literal 1.
      One,
      --  Literal 2.
      Two,
      --  Literal 3.
      Three,
      --  Literal 4.
      Four,
      --  Literal 5.
      Five,
      --  Literal 6.
      Six,
      --  Literal 7.
      Seven,
      --  Literal 8.
      Eight,
      --  Literal 9.
      Parallel,
      --  Literal 10.
      Ten,
      --  Literal 11.
      Eleven,
      --  Literal 12.
      Twelve);

end Orders;
