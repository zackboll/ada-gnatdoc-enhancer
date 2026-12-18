--  SPDX-License-Identifier: Apache-2.0
--  A generic package that declares a type named with the word.
generic
   --  Element type.
   type Element is private;
package Crates is

   --  An element in a record.
   type Parallel is record
      --  The element.
      Value : Element;
   end record;

end Crates;
