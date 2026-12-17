--  SPDX-License-Identifier: Apache-2.0
--  A qualified character literal in an expression function (Ada 2012).
package Letters is

   --  Two letters.
   type Parallel is ('A', 'B');

   --  One of the letters.
   --  @return The letter.
   function Get return Parallel;

end Letters;
